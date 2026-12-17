"""shop26 Stage B (notes/decisions/rust_port/shop26/stageB_prereg.md): the estimator's state-seeded entry point, AO2,
rule K, the shadow recorder and the label recorder. Fixture games use deals 972010-972029 (plan section 11)."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import joker_order_rule as jor  # noqa: E402
import replacement_rule as rao  # noqa: E402
import rust_score as rs  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_state as rs3  # noqa: E402

AGENT = "shop13c_s1+ov2"
FIXTURE_DEALS = (972010, 972011)
SEED_972010_4 = 10661780614186550568           # rao.state_seed vectors, computed at the freeze build
SEED_TRAIN_12 = 730871049691296144
K_DEALS = {972018: ("sale", "buy"), 972025: ("buy",)}   # deals of the test range with a K-eligible exit (scan)


def _model():
    from rust_shop_panel import agent_row
    path, flags = agent_row(AGENT)
    if not (ROOT / path).exists():
        pytest.skip("model absent")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(ROOT / path), device="cpu"), flags


@pytest.fixture(scope="module")
def model_flags():
    return _model()


@pytest.fixture(scope="module")
def exits(model_flags):
    """The snapshot at every AO firing (Antes 3-8 shop exits) of AO games on FIXTURE_DEALS."""
    model, flags = model_flags
    from evaluate import make_env
    caps, real = [], jor.fire

    def spy(env, rw, seed, step, visit, null=False):
        caps.append({"d": copy.deepcopy(rs3.snapshot_of(rw.cache).d), "deal": seed, "visit": visit})
        return real(env, rw, seed, step, visit, null)
    jor.fire = spy
    try:
        for deal in FIXTURE_DEALS:
            rss.play_seed(make_env(**flags), model, rss.ShopController("AO"), deal)
    finally:
        jor.fire = real
    assert caps, "no AO firing on the fixture deals"
    return caps


def _with(d, keys, sell_all=True):
    """`d` with its jokers replaced by `keys` (engine debug_add, in order); key may be (key, edition)."""
    g = rs.game_from_dict(copy.deepcopy(d))
    if sell_all:
        while rs.game_to_dict(g)["areas"]["jokers"]:
            g.step(["SellCard", "jokers", 0])
    for k in keys:
        key, ed = (k, None) if isinstance(k, str) else k
        g.debug_add(key, **({"edition": ed} if ed else {}))
    out = rs.game_to_dict(g)
    assert out["phase"] == "shop"
    return out


# ------------------------------------------------------------------------------------------------ the estimator
def test_state_seed_known_vectors():
    assert rao.state_seed({"run": {"seed": "972010"}, "game": {"round": 4}}) == SEED_972010_4
    assert rao.state_seed({"run": {"seed": "TRAIN3x1_17"}, "game": {"round": 12}}) == SEED_TRAIN_12


def test_state_seed_is_sha256_of_seed_and_round(exits):
    d = exits[0]["d"]
    key = hashlib.sha256(f"shop26|{d['run']['seed']}|{int(d['game']['round'])}".encode("utf-8")).digest()
    assert rao.state_seed(d) == int.from_bytes(key[:8], "big")
    later = next(e["d"] for e in exits if e["d"]["game"]["round"] != d["game"]["round"])
    assert rao.state_seed(later) != rao.state_seed(d)


def test_from_state_deterministic_public_and_apart_from_r(exits):
    d = exits[-1]["d"]
    a, b = rao.Estimator.from_state(d), rao.Estimator.from_state(copy.deepcopy(d))
    assert [x.tolist() for x in a.draws] == [x.tolist() for x in b.draws]
    shuffled = copy.deepcopy(d)
    deck = shuffled["areas"]["deck"]
    shuffled["areas"]["deck"] = [deck[i] for i in np.random.default_rng(3).permutation(len(deck))]
    c = rao.Estimator.from_state(shuffled)
    size = a.size(d)
    assert a.public_hands(size) == c.public_hands(size)              # the hidden deck order changes nothing
    r = rao.Estimator(d, exits[-1]["deal"], exits[-1]["visit"])       # R's own seeding is untouched
    assert [x.tolist() for x in r.draws] != [x.tolist() for x in a.draws]
    seed = rao.state_seed(d)
    assert a.seed_base == (seed % 1_000_000) * 1000


def test_scores_in_order_equals_scores_in_ao_order(exits):
    d = next(e["d"] for e in exits if len(e["d"]["areas"]["jokers"]) >= 2)
    est = rao.Estimator.from_state(d)
    jokers, _ = rao.ao_order(d)
    assert est.scores_in_order(d, jokers).tolist() == est.scores(d).tolist()


def test_neutral_resets_played_this_round_only(exits):
    d = copy.deepcopy(exits[-1]["d"])
    first = next(iter(d["hands"]))
    d["hands"][first]["played_this_round"] = 3
    n = rao.neutral(d)
    assert d["hands"][first]["played_this_round"] == 3                # the input is not changed
    assert all(h["played_this_round"] == 0 for h in n["hands"].values())
    n2 = copy.deepcopy(n)
    for k in n2["hands"]:
        n2["hands"][k]["played_this_round"] = d["hands"][k]["played_this_round"]
    assert n2 == d


def test_card_sharp_neutral_snapshot(exits):
    """Card Sharp's x3 needs played_this_round > 1 (jackdaw-core batch_b.rs:148): a stale count from the last blind
    raises the score, the neutral snapshot does not."""
    base = _with(exits[-1]["d"], ["j_card_sharp"])
    est = rao.Estimator.from_state(base)
    stale = copy.deepcopy(base)
    for h in stale["hands"].values():
        h["played_this_round"] = 2
    jk = base["areas"]["jokers"]
    assert est.scores_in_order(stale, jk).mean() > est.scores_in_order(rao.neutral(stale), jk).mean()
    assert est.scores_in_order(rao.neutral(stale), jk).tolist() == est.scores_in_order(rao.neutral(base), jk).tolist()


# ------------------------------------------------------------------------------------------------ AO2
def _late(exits):
    return next(e["d"] for e in exits if int(e["d"]["round_resets"]["ante"]) >= 3)


def _keys(d, order):
    k = {int(c["sort_id"]): c["center"] for c in d["areas"]["jokers"]}
    return [k[s] for s in order]


def _target_of(keys, copier="j_blueprint"):
    p = keys.index(copier)
    t = jor.resolve(keys, p)
    return None if t is None else keys[t]


def test_compat_list_matches_engine_source():
    import re
    src = Path("/home/lostcase/.cache/jdrust/src/crates/jackdaw-data/src/generated.rs")
    if not src.exists():
        pytest.skip("engine source absent")
    text = src.read_text()
    compat = sorted(m.group(1) for m in re.finditer(
        r'key: "(j_[a-z0-9_]+)",(?:(?!key: ").){0,700}?blueprint_compat: true', text, re.S))
    assert tuple(compat) == jor.COMPAT
    import json
    assert hashlib.sha256(json.dumps(compat).encode()).hexdigest() == jor.COMPAT_SHA256


def test_protected_keys_are_copyable_r_e_u_g():
    import json
    keys = jor.protected_keys()
    assert len(keys) == 54 and set(keys) <= set(jor.COMPAT)
    assert {"j_acrobat", "j_mail", "j_green_joker", "j_space"} <= set(keys)
    assert not {"j_credit_card", "j_egg", "j_golden"} & set(keys)          # not copyable: a copier there is idle
    assert hashlib.sha256(json.dumps(list(keys), separators=(",", ":")).encode()).hexdigest() == \
        "6171e1b46fa70f30188ef777eb002093dd0996521b9252909813324c176a567f"


def test_resolver_follows_engine_rule():
    assert jor.resolve(["j_joker", "j_blueprint", "j_cavendish"], 1) == 2
    assert jor.resolve(["j_joker", "j_cavendish", "j_blueprint"], 2) is None          # rightmost: nothing
    assert jor.resolve(["j_brainstorm", "j_joker"], 0) is None                        # leftmost Brainstorm: itself
    assert jor.resolve(["j_mail", "j_brainstorm"], 1) == 0                            # any target, no effect test
    assert jor.resolve(["j_blueprint", "j_blueprint", "j_joker"], 0) == 2             # chain
    assert jor.resolve(["j_brainstorm", "j_blueprint", "j_brainstorm"], 1) is None    # loop
    assert jor.idle_count(["j_blueprint", "j_cavendish"], [1, 2]) == 0
    assert jor.idle_count(["j_blueprint", "j_credit_card"], [1, 2]) == 1              # not blueprint_compat


def test_ao2_equals_ao_without_a_copier(exits):
    for e in exits:
        d = e["d"]
        if any(c["center"] in jor.COPIERS for c in d["areas"]["jokers"]):
            continue
        dec = jor.decide_v2(d)
        board = [jor.classify(c, jor.board_ctx(d)) for c in d["areas"]["jokers"]]
        want = [board[i].sid for i in jor.target(board).perm] if not jor.noop_reason(board) else [j.sid for j in board]
        assert dec.kind == "ao" and dec.order == want


def test_owner_cavendish_board(exits):
    d = _with(_late(exits), ["j_blueprint", "j_joker", "j_cavendish", "j_jolly"])
    dec = jor.decide_v2(d)
    keys = _keys(d, dec.order)
    assert dec.kind == "copier" and not dec.row["unsupported"]
    assert keys[-2:] == ["j_blueprint", "j_cavendish"], keys          # left of Cavendish, both at the right end


def test_owner_weak_xmult_board_copies_plus_mult(exits):
    d = _with(_late(exits), ["j_blueprint", "j_ramen", "j_jolly", "j_joker"])
    ramen = next(c for c in d["areas"]["jokers"] if c["center"] == "j_ramen")
    assert float(ramen["ability"]["x_mult"]) == 2.0                    # debug_add's fresh Ramen
    ramen["ability"]["x_mult"] = 1.3                                   # the owner's worn-down Ramen (0f)
    dec = jor.decide_v2(d)
    assert _target_of(_keys(d, dec.order)) in ("j_jolly", "j_joker"), dec.row


def test_owner_baron_board_is_scored(exits):
    d = _with(_late(exits), ["j_baron", "j_blueprint", "j_joker"])
    dec = jor.decide_v2(d)
    assert dec.kind == "copier" and not dec.row["unsupported"] and "j_baron" in dec.row["compat_targets"]
    assert float(dec.row["mean_best"]) >= float(dec.row["mean_base"])


def test_owner_acrobat_target_is_kept(exits):
    d = _with(_late(exits), ["j_blueprint", "j_acrobat", "j_joker"])
    dec = jor.decide_v2(d)
    assert _target_of(_keys(d, dec.order)) == "j_acrobat", dec.row


def test_mail_in_rebate_copy_keeps_live_order(exits):
    d = _with(_late(exits), ["j_joker", "j_blueprint", "j_mail"])
    dec = jor.decide_v2(d)
    sids = [int(c["sort_id"]) for c in d["areas"]["jokers"]]
    assert dec.row["protect_live"] == 1 and _target_of(_keys(d, dec.order)) == "j_mail"
    assert dec.order == sids


def test_ante1_copier_board_baseline_is_live(exits):
    d = _with(_late(exits), ["j_cavendish", "j_blueprint", "j_joker"])
    d["round_resets"] = dict(d["round_resets"], ante=1)
    dec = jor.decide_v2(d)
    assert dec.kind == "copier" and dec.row["sids_base"] == dec.row["sids_live"]


def test_protect_live_is_terminal(exits):
    d = _with(_late(exits), ["j_joker", "j_blueprint", "j_mail"])
    calls = []

    def never(nd, orders):
        calls.append(len(orders))
        raise AssertionError("protect_live must not score candidates")
    dec = jor.decide_v2(d, scorer=never)
    assert calls == [] and dec.row["protect_live"] == 1 and dec.row["chosen"] == "live"
    assert dec.row["status"] == "protect_live" and dec.order == [int(c["sort_id"]) for c in d["areas"]["jokers"]]


def test_resolver_chain_and_loop_match_engine_scoring(exits):
    """Sol r2 S1: on every order of {Brainstorm, Blueprint, Brainstorm, Joker} (chains and loops), orders the resolver
    gives the same number of Joker copies score the same in the engine, and more copies score more."""
    import itertools
    d = _with(_late(exits), ["j_brainstorm", "j_blueprint", "j_brainstorm", "j_joker"])
    jk = d["areas"]["jokers"]
    joker = next(int(c["sort_id"]) for c in jk if c["center"] == "j_joker")
    est, nd = rao.Estimator.from_state(d), rao.neutral(d)
    by_n: dict[int, list] = {}
    for perm in itertools.permutations(jk):
        keys, sids = [c["center"] for c in perm], [int(c["sort_id"]) for c in perm]
        n = sum(1 for t in jor.assignment(keys, sids).values() if t == joker)
        by_n.setdefault(n, []).append(np.asarray(est.scores_in_order(nd, list(perm)), dtype=float))
    assert sorted(by_n) == [0, 1, 2, 3], sorted(by_n)
    for n, ss in by_n.items():
        assert all(np.array_equal(x, ss[0]) for x in ss), n
    means = [float(np.mean(by_n[n][0])) for n in sorted(by_n)]
    assert all(a < b for a, b in zip(means, means[1:])), means


def test_face_down_guard(exits):
    d = _with(_late(exits), ["j_cavendish", "j_blueprint", "j_joker"])
    d["areas"]["jokers"][2]["facing"] = "back"
    with pytest.raises(AssertionError):
        jor.decide_v2(d)                                                 # Antes 3-8: fail closed, as AO
    d["round_resets"] = dict(d["round_resets"], ante=2)
    dec = jor.decide_v2(d)
    assert dec.row["unsupported"] == "hidden" and dec.row["chosen"] == "live"


def test_stone_gate_before_candidates(exits):
    """Sol r3 should-fix 1: a Stone card owned with a STONE_SUPPRESS joker held keeps AO's baseline, logged `stone`,
    before any candidate is built or scored."""
    d = _with(_late(exits), ["j_vampire", "j_blueprint", "j_joker"])
    d["areas"]["deck"][0] = dict(d["areas"]["deck"][0], center="m_stone")
    calls = []
    dec = jor.decide_v2(d, scorer=lambda nd, orders: calls.append(1) or [np.ones(32) for _ in orders])
    assert calls == [] and dec.row["status"] == "stone" and dec.order == [int(x) for x in dec.row["sids_base"].split()]
    assert dec.row["n_cands"] == ""


def test_ties_and_failures_keep_the_baseline(exits):
    d = _with(_late(exits), ["j_blueprint", "j_joker", "j_cavendish"])
    same = jor.decide_v2(d, scorer=lambda nd, orders: [np.ones(32) for _ in orders])
    assert same.order == [int(x) for x in same.row["sids_base"].split()] and same.row["chosen"] == "baseline"

    def boom(nd, orders):
        raise ValueError("forced")
    bad = jor.decide_v2(d, scorer=boom)
    assert bad.row["unsupported"].startswith("ValueError") and bad.row["sids_chosen"] == bad.row["sids_base"]


# ------------------------------------------------------------------------------------------------ rule K
import copier_trade_rule as kr  # noqa: E402


def _offer(d, held, offer="j_blueprint", dollars=20, edition=None):
    """`d` with jokers `held` and a single joker offer `offer` (an engine-made card moved into the shop)."""
    g = rs.game_from_dict(copy.deepcopy(d))
    while rs.game_to_dict(g)["areas"]["jokers"]:
        g.step(["SellCard", "jokers", 0])
    for k in held:
        g.debug_add(k)
    sid = g.debug_add(offer, **({"edition": edition} if edition else {}))
    x = rs.game_to_dict(g)
    card = next(c for c in x["areas"]["jokers"] if int(c["sort_id"]) == int(sid))
    x["areas"]["jokers"] = [c for c in x["areas"]["jokers"] if int(c["sort_id"]) != int(sid)]
    x["areas"]["shop_jokers"] = [dict(card, added_to_deck=False)]
    x["game"] = dict(x["game"], dollars=dollars)
    return rs.game_to_dict(rs.game_from_dict(x))      # round trip through the engine


def _all_sellable(d):
    return list(range(len(d["areas"]["jokers"])))


def test_k_free_slot_is_a_direct_buy(exits):
    d = _offer(_late(exits), ["j_joker", "j_cavendish"], dollars=20)
    p = kr.paths(d, _all_sellable(d), {0: True}, False, False)
    assert p.eligible and [t.sale for t in p.trades] == [None] and p.offers[0]["path"] == "direct"
    post = p.trades[0].post
    assert int(post["game"]["dollars"]) == 20 - p.trades[0].cost
    assert "j_blueprint" in [c["center"] for c in post["areas"]["jokers"]]


def test_k_full_board_sells_only_score_jokers(exits):
    d = _offer(_late(exits), ["j_acrobat", "j_joker", "j_mail", "j_green_joker", "j_space"], dollars=9)
    p = kr.paths(d, _all_sellable(d), {0: False}, False, False)
    assert p.eligible and len(p.trades) == 1
    t = p.trades[0]
    assert t.sale_key == "j_joker" and p.offers[0]["path"] == "sale"   # Acrobat (R), Mail (E), Green (G), Space (U) kept
    keys = [c["center"] for c in t.post["areas"]["jokers"]]
    assert "j_joker" not in keys and "j_blueprint" in keys


def test_k_negative_copier_direct_on_a_full_board(exits):
    d = _offer(_late(exits), ["j_acrobat", "j_joker", "j_mail", "j_green_joker", "j_space"], dollars=20,
               edition="negative")
    p = kr.paths(d, _all_sellable(d), {0: True}, False, False)
    assert p.eligible and p.trades[0].sale is None and p.offers[0]["negative"] == 1


def test_k_no_sale_candidate(exits):
    d = _offer(_late(exits), ["j_acrobat", "j_mail", "j_green_joker", "j_space", "j_dusk"], dollars=30)
    p = kr.paths(d, _all_sellable(d), {0: False}, False, False)
    assert not p.eligible and p.offers[0]["reason"] == "no_sale_candidate"


def test_k_credit_is_not_cash(exits):
    d = _offer(_late(exits), ["j_credit_card", "j_acrobat"], dollars=3)
    p = kr.paths(d, _all_sellable(d), {0: True}, False, False)      # the engine would allow the buy into debt
    assert not p.eligible and p.offers[0]["reason"] == "no_cash"


def test_k_gates(exits):
    d = _offer(_late(exits), ["j_joker"], dollars=20)
    assert kr.paths(d, [0], {0: True}, True, False).gate == "hidden"
    s = _offer(_late(exits), ["j_vampire"], dollars=20)
    p = kr.paths(s, [0], {0: True}, False, True)
    assert p.gate == "stone" and not p.eligible


def test_k_choice_ties_prefer_direct_then_lower_index():
    trades = [kr.Trade(1, 11, "j_blueprint", 10, 3), kr.Trade(0, 10, "j_brainstorm", 10, None),
              kr.Trade(1, 11, "j_blueprint", 10, 1)]
    t, info = kr.choose({}, trades, "AO2", scorer=lambda d, ts: [np.ones(4) for _ in ts])
    assert t is trades[1]
    t, _ = kr.choose({}, [trades[0], trades[2]], "AO2", scorer=lambda d, ts: [np.ones(4) for _ in ts])
    assert t is trades[2]
    t, info = kr.choose({}, trades, "AO2", scorer=lambda d, ts: [np.ones(4) * (ts[0] is trades[0])])
    assert t is trades[0]

    def part(d, ts):                                                    # trade 1 cannot be scored: skipped, counted
        if ts[0] is trades[1]:
            raise ValueError("x")
        return [np.ones(4) * (2 if ts[0] is trades[2] else 1)]
    t, info = kr.choose({}, trades, "AO2", scorer=part)
    assert t is trades[2] and info["k_scorer_fail"] == 1
    t, info = kr.choose({}, trades, "AO2", scorer=lambda d, ts: (_ for _ in ()).throw(ValueError("x")))
    assert t is None and info["k_scorer_fail"] == 3 and info["unsupported"]


def test_kk_mask_and_lift():
    class FA:
        def __init__(self, t, e):
            self.action_type, self.entity_target = t, e
    table = [FA(kr.NEXT_ROUND, None), FA(kr.SELL_JOKER, 0), FA(kr.SELL_JOKER, 1)]
    m, n, lift = kr.kk_mask(np.array([True, True, True]), table, [7, 9], 9)
    assert m.tolist() == [True, True, False] and n == 1 and lift == 0
    m, n, lift = kr.kk_mask(np.array([False, False, True]), table, [7, 9], 9)
    assert m.tolist() == [False, False, True] and lift == 1
    tr = kr.Tracker("Kf")
    tr.bought = 9
    assert tr.restrict(np.array([True, True, True]), table, [7, 9], "shop", 1).tolist() == [True, True, True]


# ------------------------------------------------------------------------------------------------ integration
def _play(model_flags, arm, deal):
    model, flags = model_flags
    from evaluate import make_env
    tr = []
    ctrl = rss.ShopController(arm)
    row = rss.play_seed(make_env(**flags), model, ctrl, deal, [], trace=tr)
    return row, tr


def test_scan_equals_plain_ao(model_flags):
    """The recorder never changes the game: AO26 plays exactly AO's game (every step, action and state hash)."""
    for deal in (972012, 972013, 972014):
        a_row, a_tr = _play(model_flags, "AO", deal)
        s_row, s_tr = _play(model_flags, "AO26", deal)
        assert a_tr == s_tr and a_row["blinds"] == s_row["blinds"] and a_row["ao_log"] == s_row["ao_log"]
        assert s_row["engine_steps"] == s_row["agent_steps"] + s_row["rule_swaps"]


@pytest.fixture(scope="module")
def k_games(model_flags):
    out = {(arm, deal): _play(model_flags, arm, deal)[0] for deal in K_DEALS for arm in ("AO2", "KkAO2", "KfAO2")}
    out.update({(arm, 972018): _play(model_flags, arm, 972018)[0] for arm in ("AO26", "KkAO", "KfAO")})   # Sol r2 S1
    return out


def _cell(row, arm, agent=AGENT):
    """A runner result cell built from play_seed rows, split into streams exactly as run_job splits them (the
    recorder streams are empty: _play has no BlindRecorder)."""
    from rust_shop_panel import RECORDER_STREAMS, arm_streams
    rows = [dict(r) for r in (row if isinstance(row, list) else [row])]
    names = [k for k in arm_streams(arm, {}) if k not in RECORDER_STREAMS]
    out = {"agent": agent, "arm": arm, "identity": {}, "rows": [], "events": [], "hand_events": [], "offers": [],
           **{k: [] for k in RECORDER_STREAMS}, **{k: [] for k in names}, "ao_log": [], "lh_log": []}
    for r in rows:
        r.pop("s26_side", None)
        for k in names:
            out[k] += r.pop(k, [])
        out["rows"].append(r)
    return out


def _first(row):
    return next(x for x in row["s26_exits"] if int(x["first_eligible"]) == 1)


def test_k_prefix_identity_same_trade_and_accounting(k_games):
    import shop26_check as c26
    for deal in K_DEALS:
        base = k_games[("AO2", deal)]
        assert base["s26_first_eligible_step"] >= 0 and base["k_fired"] == 0 if "k_fired" in base else True
        trades = []
        for arm in ("KkAO2", "KfAO2"):
            row = k_games[(arm, deal)]
            assert {f: str(_first(row)[f]) for f in c26.PREFIX} == {f: str(_first(base)[f]) for f in c26.PREFIX}
            assert row["k_fired"] == 1 and row["k_traded"] == 1 and len(row["k_log"]) == 1
            k = row["k_log"][0]
            assert int(k["step"]) == int(_first(row)["step"])
            trades.append((k["sell_sid"], k["buy_sid"], k["hash_after"]))
            assert row["engine_steps"] == row["agent_steps"] + row["rule_swaps"] + row["k_rule_steps"]
            assert int(k["dollars_after"]) == int(k["dollars"]) + int(k["sell_value"] or 0) - int(k["cost"])
        assert trades[0] == trades[1]


def test_k_labels_valid_and_rebuilt(k_games, model_flags):
    import shop26_stage_b as s26
    _, flags = model_flags
    for deal, kinds in K_DEALS.items():
        row = k_games[("KkAO2", deal)]
        labs = row["s26_side"]["labels"]
        assert tuple(lab["kind"] for lab in labs) == kinds and row["k_labels_illegal"] == 0
        k = row["k_log"][0]
        for lab in labs:
            assert lab["pair_valid"] == 1 and lab["row"] in lab["mask_true"]
            t, e = lab["table"][lab["row"]][0], lab["table"][lab["row"]][1]
            d = lab["d"]
            if lab["kind"] == "sale":
                assert t == kr.SELL_JOKER and int(d["areas"]["jokers"][e]["sort_id"]) == int(k["sell_sid"])
            else:
                assert t == kr.BUY and int(d["areas"]["shop_jokers"][e]["sort_id"]) == int(k["buy_sid"])
            assert s26.label_ok(lab)
            rb = s26.Rebuilt(flags, d, lab["rebuild"])          # the probe tool's route restores the decision
            assert s26.obs_sha(rb.obs) == lab["obs_sha"]
            assert np.flatnonzero(rb.mask()).tolist() == lab["mask_true"]
            assert s26.table_rows(rb.table()) == [tuple(x) if isinstance(x, list) else x for x in lab["table"]]
        assert k["pre_full"] == int(kinds == ("sale", "buy")) and k["exit_order"]
        assert str(k["exit_target_sid"]) != "" and k["exit_target_key"] != ""


def _bank(labels):
    """The bank hash of a game's valid labels: what fitting reads (Sol r2 M6)."""
    import json
    rows = [(lab["kind"], lab["row"], lab["obs_sha"], lab["mask_true"], json.dumps(lab["table"]))
            for lab in labels if lab["pair_valid"] == 1]
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def test_label_bank_replays_independently(k_games, model_flags):
    """An independent replay of each Kk game (sale-funded 972018, direct 972025) gives the same valid label bank
    (hash), not the same object."""
    for deal in K_DEALS:
        again, _ = _play(model_flags, "KkAO2", deal)
        assert again is not k_games[("KkAO2", deal)]
        assert _bank(again["s26_side"]["labels"]) == _bank(k_games[("KkAO2", deal)]["s26_side"]["labels"])


def test_rebuilt_sale_steps_to_the_saved_buy_boundary(k_games, model_flags):
    """Sol r2 M6: the rebuilt pre-sale state, stepped through K's sale as a scripted step, reaches the saved buy
    decision: its observation, mask, ordered table and counters (cap +1, base steps +1, agent steps unchanged)."""
    import shop26_stage_b as s26
    _, flags = model_flags
    sale, buy = k_games[("KkAO2", 972018)]["s26_side"]["labels"]
    assert s26.sale_reaches_buy(flags, sale, buy)                    # the predicate coverage counts with
    bad = dict(buy, rebuild=dict(buy["rebuild"], max_steps=int(buy["rebuild"]["max_steps"]) + 1))
    assert not s26.sale_reaches_buy(flags, sale, bad)                # a wrong cap is not evaluable (Sol r4 4)


def test_ao_family_k_arms_on_972018(k_games):
    """Sol r2 S1: KkAO and KfAO pass the prefix, same-trade and rank-order checks against AO26 on 972018."""
    import shop26_check as c26
    data = {"base": {"results": [_cell(k_games[("AO26", 972018)], "AO26")]},
            "kk": {"results": [_cell(k_games[("KkAO", 972018)], "KkAO")]},
            "kf": {"results": [_cell(k_games[("KfAO", 972018)], "KfAO")]}}
    real = c26.load
    c26.load = data.__getitem__
    try:
        one = {AGENT: [972018]}
        assert c26.pairs("AO", "base", "kk", "kf", one, one, [(972000, 972099)]).fails == 0
        assert c26.rank_order("kk").fails == 0 and c26.rank_order("kf").fails == 0
        two = {AGENT: [972018, 972019]}
        assert c26.pairs("AO", "base", "kk", "kf", two, two, [(972000, 972099)]).fails > 0     # a missing deal fails
    finally:
        c26.load = real
    assert k_games[("KkAO", 972018)]["k_traded"] == 1


def test_kk_masks_the_bought_copier(k_games):
    kk, kf = k_games[("KkAO2", 972025)], k_games[("KfAO2", 972025)]
    assert kk["kk_lifts"] == 0 and kf["kk_masked_steps"] == 0
    assert kk["kk_masked_steps"] > 0 or kk["k_copier_removed"] == 1


def test_k_checks_refuse_missing_evidence(k_games):
    """Sol r2 M4-M5, r3 2: the AO2-family pairs check passes on the real games with a sparse K list (the baseline also
    holds an ineligible game) and fails on a missing cell, a missing K row or a K list short of an eligible game."""
    import shop26_check as c26
    deals = sorted(K_DEALS)
    idle = dict(k_games[("AO2", 972018)], seed=972040, s26_first_eligible_step=-1, s26_stratum="", s26_exits=[],
                s26_exits_n=0, s26_copier_held_any=0, k_labels=0, ao2_log=[], ao_log=[])
    base = _cell([k_games[("AO2", d)] for d in deals] + [idle], "AO2")
    data = {"base": {"results": [base]},
            "kk": {"results": [_cell([k_games[("KkAO2", d)] for d in deals], "KkAO2")]},
            "kf": {"results": [_cell([k_games[("KfAO2", d)] for d in deals], "KfAO2")]},
            "kf_nok": {"results": [dict(_cell([k_games[("KfAO2", d)] for d in deals], "KfAO2"), k_log=[])]},
            "none": {"results": []}}
    real = c26.load
    c26.load = data.__getitem__
    try:
        bl, kl = {AGENT: deals + [972040]}, {AGENT: deals}
        assert c26.pairs("AO2", "base", "kk", "kf", bl, kl, [(972000, 972099)]).fails == 0
        assert c26.pairs("AO2", "base", "kk", "kf_nok", bl, kl, [(972000, 972099)]).fails > 0
        assert c26.pairs("AO2", "base", "kk", "none", bl, kl, [(972000, 972099)]).fails > 0
        assert c26.pairs("AO2", "base", "kk", "kf", bl, {AGENT: deals[:1]}, [(972000, 972099)]).fails > 0
        assert c26.rank_order("kk").fails == 0
    finally:
        c26.load = real


def test_control_check_requires_every_control(model_flags):
    """Opus r3 N2: AO26 and AO2 cells built by the runner itself (run_job, merge_chunks) on a no-copier deal pass
    `control`; a missing control, a wrong arm or a stream absent on one side fails."""
    from dataclasses import asdict

    import shop26_check as c26
    from rust_shop_panel import merge_chunks, run_job
    th = asdict(rss.THRESHOLDS)
    cells = {arm: merge_chunks([run_job((AGENT, arm, 1, (972012,), th))])[0] for arm in ("AO26", "AO2")}
    assert cells["AO26"]["rows"][0]["s26_copier_held_any"] == 0 and cells["AO2"]["rows"][0]["ao2_firings"] == 0
    assert "ao_log" not in cells["AO2"]["rows"][0] and isinstance(cells["AO2"]["ao_log"], list)
    data = {"a": {"results": [cells["AO26"]]}, "b": {"results": [cells["AO2"]]},
            "wrong": {"results": [dict(cells["AO2"], arm="AO26")]},
            "noev": {"results": [{k: v for k, v in cells["AO2"].items() if k != "events"}]}}
    real = c26.load
    c26.load = data.__getitem__
    try:
        assert c26.control("a", "b", {AGENT: [972012]}).fails == 0
        assert c26.control("a", "b", {AGENT: [972012, 972013]}).fails > 0          # a control missing on both sides
        assert c26.control("a", "wrong", {AGENT: [972012]}).fails > 0              # wrong arm
        assert c26.control("a", "noev", {AGENT: [972012]}).fails > 0               # a stream absent on one side (r3 3)
    finally:
        c26.load = real


def test_scan_shadow_fields(exits):
    """Sol r2 M2: the AO26 shadow on held-copier boards: a scored board, an excluded board (still idle-counted), and a
    hidden Ante 2 board (no idle count). AO-relative and live-relative changes are separate fields."""
    import shop26_stage_b as s26
    d = _with(_late(exits), ["j_blueprint", "j_joker", "j_cavendish"])
    f = s26.shadow_fields(d)
    assert f["n_copiers"] == 1 and f["ao2_status"] in ("changed", "margin_refused", "baseline_best", "single_candidate")
    assert f["ao2_idle_ao"] != "" and f["ao2_vs_ao"] in (0, 1) and f["ao2_vs_live"] in (0, 1)
    x = _with(_late(exits), ["j_blueprint", "j_ceremonial", "j_joker"])          # Ceremonial Dagger: AO excludes
    f = s26.shadow_fields(x)
    assert f["ao2_status"] == "excluded_dagger" and f["ao2_idle_ao"] != "" and f["ao2_vs_ao"] == 0
    h = _with(_late(exits), ["j_cavendish", "j_blueprint", "j_joker"])
    h["areas"]["jokers"][2]["facing"] = "back"
    h["round_resets"] = dict(h["round_resets"], ante=2)
    f = s26.shadow_fields(h)
    assert f["ao2_status"] == "hidden" and f["ao2_idle_ao"] == "" and f["ao2_vs_ao"] == 0


def test_runner_stage_b_gates():
    import shop26_stage_b as s26
    s26.check_stage_b_deal(922000)
    s26.check_stage_b_deal(972029)
    for bad in (921999, 930000, 972030, 973000):
        with pytest.raises(SystemExit):
            s26.check_stage_b_deal(bad)
    cell = {"agent": AGENT, "arm": "KkAO2", "rows": [{"seed": 922000, "blinds": 7, "won": 0, "s26_first_eligible_step": 3,
                                                      "s26_stratum": "blueprint", "ao2_firings": 1, "masked_taken": 0,
                                                      "dead_end": 0}], "k_log": [{"outcome": "trade"}]}
    out = s26.sealed_summary(cell)
    assert out["eligible"] == 1 and out["k_trades"] == 1
    assert not {"blinds", "won", "mean_blinds", "win_rate"} & set(out) and "7" not in str(out.get("strata"))
    pins = s26.code_pins()
    assert set(pins) == set(s26.CODE_FILES) and all(len(v) == 64 for v in pins.values())



def test_runner_refuses_two_arms_and_score_overrides(monkeypatch, tmp_path):
    """Sol r5 5, Fable r5: a Stage B run plays one arm per --out and starts without scorer override variables; both
    refusals come before any game or file."""
    import rust_shop_panel as rsp
    lst = tmp_path / "list.txt"
    lst.write_text(f"{AGENT} 972018\n")
    base = ["rust_shop_panel.py", "--agents", AGENT, "--deal-list", str(lst), "--expect", str(tmp_path / "id.json"),
            "--out", str(tmp_path / "out")]
    monkeypatch.setattr(sys, "argv", [*base, "--arms", "KkAO2", "KfAO2"])
    with pytest.raises(SystemExit, match="one arm per"):
        rsp.main()
    monkeypatch.setenv("BALATRO_SCORE_RNG", "copy")
    monkeypatch.setattr(sys, "argv", [*base, "--arms", "KkAO2"])
    with pytest.raises(SystemExit, match="scorer overrides"):
        rsp.main()
    assert not (tmp_path / "out").exists()


# ------------------------------------------------------------------------------------------------ readout (synthetic)
def test_readout_statistics_on_synthetic_data():
    """Opus r2 S4: the frozen readout's t quantile, CR1 SE, sizing output and G < 2 case on known values."""
    import shop26_readout as ro
    assert abs(ro.t_quantile(0.975, 10) - 2.228139) < 1e-5 and abs(ro.t_quantile(0.975, 1) - 12.7062) < 1e-3
    d, cl = [1.0, 2.0, 3.0, 4.0, 0.0, -1.0], [1, 1, 2, 2, 3, 3]
    c = ro.cr1(d, cl)
    assert c["N"] == 6 and c["G"] == 3 and abs(c["se"] - 1.1547005383792515) < 1e-12
    assert abs(c["lo"] - (1.5 - ro.t_quantile(0.975, 2) * c["se"])) < 1e-9
    s = ro.sizing(d, cl, 30)
    assert "mean" not in s and abs(s["se_full"] - c["se"] * (3 / 30) ** 0.5) < 1e-12
    assert abs(s["mde80"] / s["se_full"] - 2.8987) < 2e-3          # df 29, two-sided 0.05, 80% power
    assert ro.sizing([1.0, 2.0], [7, 7], 30)["mde80"].startswith("unavailable")
    for df in (1, 2, 29):                                             # Sol r3 4: size 0.05 at zero effect
        assert abs(ro.nct_power(0.0, df, ro.t_quantile(0.975, df)) - 0.05) < 1e-3
    s1 = ro.sizing([1.0, 2.0, 3.0, 0.5], [1, 1, 2, 2], 2)
    assert abs(s1["mde80"] / s1["se_full"] - 16.334) < 2e-3          # df 1
    assert ro.cr1([1.0, 2.0], [7, 7])["lo"] is None                  # G < 2: no interval
    assert ro.control_key("shop13c_s1+ov2", 922000) == hashlib.sha256(b"shop26-control|shop13c_s1|922000").hexdigest()


def _syn(agent, arm, rows, k=False):
    """A synthetic s26 cell whose recorder stream agrees with its summaries (`shop26_check.reconcile_cell`): a held
    copier gives a recorder row at step 1, an eligible game its first eligible row at `s26_first_eligible_step`, and
    with `k` K's firing there (no trade)."""
    import shop26_check as c26
    out = {"agent": agent, "arm": arm, **{s: [] for s in c26.CONTROL_STREAMS}, "rows": []}
    for x in rows:
        x, d = dict(x), int(x["seed"])
        el, ex = int(x.get("s26_first_eligible_step", -1)), []
        if int(x.get("s26_copier_held_any", 0)):
            ex.append({**{p: f"{p}{d}h" for p in c26.PREFIX}, "seed": d, "step": 1, "first_eligible": 0,
                       "k_eligible": 0, "eligible_keys": "", "held_copiers": "j_blueprint"})
        if el >= 0:
            ex.append({**{p: f"{p}{d}" for p in c26.PREFIX}, "seed": d, "step": el, "first_eligible": 1,
                       "k_eligible": 1, "eligible_keys": "j_blueprint", "held_copiers": ""})
            if k:
                out["k_log"].append({"seed": d, "step": el, "outcome": "no_trade_unsupported", "path": "",
                                     "sell_sid": "", "buy_sid": "", "hash_after": "", "exit_order": "-",
                                     "unsupported": "synthetic"})
        x.update(s26_exits_n=len(ex), s26_final_hash=f"h{d}", s26_chain_end=f"c{d}", k_labels=0)
        out["s26_exits"] += ex
        out["rows"].append(x)
    return out


def test_readout_refuses_incomplete_inputs(monkeypatch):
    """Sol r3 3: the readout's scan, AO2 and K key sets must be exactly the declared ones before any number."""
    import shop26_check as c26
    import shop26_readout as ro

    def row(deal, held=0, el=-1, stratum="", blinds=5):
        return {"seed": deal, "blinds": blinds, "s26_copier_held_any": held, "s26_first_eligible_step": el,
                "s26_stratum": stratum, "s26_final_hash": f"h{deal}", "s26_chain_end": f"c{deal}"}
    monkeypatch.setattr(ro, "_LOADED", {})                          # the readout reads each out once per process
    monkeypatch.setattr(ro, "BLOCK", (922000, 922299))
    agents = list(c26.MODEL_SHA256)
    streams = {s: [] for s in c26.CONTROL_STREAMS}
    scan = {"results": [_syn(a, "AO26", [row(d, held=int(d % 7 == 0), el=3 if d % 11 == 0 else -1,
                                             stratum="blueprint" if d % 11 == 0 else "") for d in range(922000, 922300)])
                        for a in agents]}
    short = {"results": [_syn(c["agent"], "AO26", c["rows"][:-1]) for c in scan["results"]]}
    data = {"scan": scan, "short": short}
    monkeypatch.setattr(c26, "load", data.__getitem__)
    ao = ro.scan_rows(["scan"], False)
    with pytest.raises(SystemExit):
        ro.scan_rows(["short"], False)                                   # a missing scan game
    union, controls = ro.union_controls(ao, False)
    assert len(controls) == 3 * ro.N_CONTROLS and not set(union) & set(controls)
    a2 = {"results": [_syn(a, "AO2", [ao[(a, d)] for (b, d) in sorted(union + controls) if b == a]) for a in agents]}
    a2_offers = {"results": [dict(c, offers=[{"seed": controls[0][1], "key": "x"}]) if c["agent"] == controls[0][0]
                             else c for c in a2["results"]]}
    a2_missing = {"results": [_syn(c["agent"], "AO2", c["rows"][1:]) for c in a2["results"]]}
    data.update(a2=a2, a2_missing=a2_missing)
    fam, _ = ro.family_rows("AO2", ["scan"], ["a2"], False)
    data["a2_offers"] = a2_offers
    with pytest.raises(SystemExit):
        ro.family_rows("AO2", ["scan"], ["a2_offers"], False)            # a control differs in the offers stream
    with pytest.raises(SystemExit):
        ro.family_rows("AO2", ["scan"], ["a2_missing"], False)           # a union game missing in AO2
    with pytest.raises(SystemExit):
        ro.family_rows("AO2", ["scan"], None, False)                     # no AO2 input at all
    el = sorted(ro.eligible(fam))
    tranche = [k for k in el if ro.in_range(k[1], ro.TRANCHE)]
    kk = {"results": [_syn(a, "KkAO2", [dict(ao[k], blinds=6) for k in tranche if k[0] == a], k=True) for a in agents]}
    kf = {"results": [_syn(a, "KfAO2", [ao[k] for k in tranche if k[0] == a], k=True) for a in agents]}
    kk_short = {"results": [_syn(c["agent"], "KkAO2", c["rows"][1:], k=True) for c in kk["results"]]}
    kf_nofire = {"results": [dict(c, k_log=c["k_log"][1:]) for c in kf["results"]]}
    data.update(kk=kk, kf=kf, kk_short=kk_short, kf_nofire=kf_nofire)
    ro.cmd_tranche("AO2", ["scan"], ["a2"], False, ["kk"], ["kf"])
    with pytest.raises(SystemExit):
        ro.cmd_tranche("AO2", ["scan"], ["a2"], False, ["kk_short"], ["kf"])   # a tranche game missing in Kk
    with pytest.raises(SystemExit):
        ro.cmd_tranche("AO2", ["scan"], ["a2"], False, ["kk"], ["kf_nofire"])  # complete rows, a K firing missing


def test_code_files_cover_a_played_game():
    """Advisor (build review): every project module a Stage B game imports, in a fresh process that plays one KkAO2
    game through run_job, is pinned in `shop26_stage_b.CODE_FILES`. Closed with Stage B: on jackdaw >= 1.3.0 the
    played game also imports `native_eval.py` (unit 6.2's `run_of`), which Stage B's frozen list predates."""
    from importlib.metadata import version
    if tuple(int(x) for x in version("jackdaw").split("+")[0].split(".")[:2]) >= (1, 3):
        pytest.skip("jackdaw >= 1.3.0 (upgrade 17 Dec 2026, notes/decisions/upstream/jackdaw_130/): Stage B's frozen "
                    "CODE_FILES predate native_eval.py, which run_job now imports; closed round, pinned list kept")
    import json
    import os
    import subprocess
    import shop26_stage_b as s26
    code = (
        "import sys, json; from pathlib import Path; from dataclasses import asdict\n"
        f"sys.path.insert(0, {str(ROOT / 'scripts')!r})\n"
        "import rust_scripted_shop as rss\n"
        "from rust_shop_panel import run_job\n"
        f"run_job(({AGENT!r}, 'KkAO2', 1, (972018,), asdict(rss.THRESHOLDS)))\n"
        f"here = Path({str(ROOT / 'scripts')!r}).resolve()\n"
        "print(json.dumps(sorted({Path(m.__file__).name for m in list(sys.modules.values())\n"
        "      if getattr(m, '__file__', None) and Path(m.__file__).resolve().parent == here})))\n")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    ran = set(json.loads(out.stdout.strip().splitlines()[-1]))
    tools = {"machine.py", "raw_files.py"}
    assert ran - tools <= set(s26.CODE_FILES), sorted(ran - tools - set(s26.CODE_FILES))


def test_k_lists_one_per_block(monkeypatch):
    """review-diff r3 (both axes): k-lists writes one list per partition inside one block (tranche, rest, extension),
    so `pairs` reads each against that block's baseline."""
    import shop26_check as c26
    import shop26_readout as ro
    agents = list(c26.MODEL_SHA256)

    def row(d):
        el = d % 13 == 0
        return {"seed": d, "blinds": 5, "s26_copier_held_any": 0, "s26_first_eligible_step": 3 if el else -1,
                "s26_stratum": "blueprint" if el else ""}
    scan = {"results": [_syn(a, "AO26", [row(d) for lo, hi in (ro.BLOCK, ro.EXTENSION) for d in range(lo, hi + 1)])
                        for a in agents]}
    monkeypatch.setattr(ro, "_LOADED", {})                          # the readout reads each out once per process
    monkeypatch.setattr(c26, "load", {"scan": scan}.__getitem__)
    written = {}
    monkeypatch.setattr(ro, "write_list", lambda path, keys: written.setdefault(Path(path).name, list(keys)) and "x")
    monkeypatch.setattr(Path, "mkdir", lambda self, **kw: None)
    ro.cmd_k_lists("AO", ["scan"], None, True, "unused")
    assert set(written) == {"k_AO_tranche.txt", "k_AO_rest.txt", "k_AO_extension.txt"}
    for name, rng in (("tranche", ro.TRANCHE), ("rest", (ro.TRANCHE[1] + 1, ro.BLOCK[1])), ("extension", ro.EXTENSION)):
        ks = written[f"k_AO_{name}.txt"]
        assert ks and all(rng[0] <= d <= rng[1] for _, d in ks)


def test_reconcile_and_decision_records(monkeypatch, k_games):
    """Sol r4 2-3: a cell whose summary disagrees with its recorder stream is refused; a readout must follow the
    recorded decisions; `pairs` reads explicitly given K outs even for an empty list."""
    import shop26_check as c26
    import shop26_readout as ro
    cell = _cell(k_games[("AO26", 972018)], "AO26")
    assert c26.reconcile_cell(cell) == []
    short = dict(cell, s26_exits=cell["s26_exits"][1:])
    assert c26.reconcile_cell(short)                                     # a recorder row missing
    rec = {"step": "o2", "reorder": "AO", "extension": False, "smoke": False}
    monkeypatch.setattr(Path, "read_text", lambda self: json.dumps(rec))
    ro.check_record("x", "o2", reorder="AO", extension=False, smoke=False)
    with pytest.raises(SystemExit):
        ro.check_record("x", "o2", reorder="AO2", extension=False, smoke=False)     # an unselected family
    with pytest.raises(SystemExit):
        ro.check_record("x", "o2", reorder="AO", extension=True, smoke=False)       # past an initial-only decision
    monkeypatch.undo()
    data = {"base": {"results": [cell]}, "kk": {"results": [_cell(k_games[("KkAO", 972018)], "KkAO")]}}
    monkeypatch.setattr(c26, "load", data.__getitem__)
    base_only = {AGENT: [972018]}
    assert c26.pairs("AO", "base", "kk", "kk", base_only, {}, [(972100, 972199)]).fails > 0   # given K rows, empty list
    assert c26.pairs("AO", "base", "-", "-", base_only, {}, [(972100, 972199)]).fails == 0


def test_label_group_must_match_the_k_trade(monkeypatch, k_games):
    """Sol r5 4: a game's labels count only as the complete group of its one K trade (path kinds in k_step order, the
    trade's step and sort ids); a group flagged invalid counts zero; a group flagged valid that fails stops."""
    import shop26_readout as ro
    for deal, kinds in K_DEALS.items():
        row = k_games[("KkAO2", deal)]
        side, krow = row["s26_side"], row["k_log"][0]
        summary = {k: v for k, v in row.items() if not isinstance(v, (list, dict))}

        def check(labels, k=krow, n=None):
            s = dict(side, labels=labels)
            monkeypatch.setattr(ro, "_side", lambda *a: s)
            return ro.trade_labels("o", AGENT, "KkAO2", deal, dict(summary, k_labels=len(labels) if n is None else n), k)
        assert [lab["kind"] for lab in check(side["labels"])] == list(kinds)
        assert check([dict(lab, pair_valid=0) for lab in side["labels"]]) == []          # counts zero
        assert check([]) == []                                                          # nothing captured
        assert check([dict(side["labels"][-1], pair_valid=0, k_step=0)]) == []           # a partial capture, invalid
        bad = [[dict(lab, step=lab["step"] + 1) for lab in side["labels"]],                 # another step
               [dict(lab, copier_sid=-5) for lab in side["labels"]],                        # another copier
               side["labels"][1:] if len(kinds) == 2 else side["labels"] * 2,               # a partial or doubled group
               [dict(lab, pair_valid=i % 2) for i, lab in enumerate(side["labels"] * 2)]]   # mixed flags
        for labels in bad:
            with pytest.raises(SystemExit):
                check(labels)
        with pytest.raises(SystemExit):
            check(side["labels"], k=None)                                               # labels without a firing
        with pytest.raises(SystemExit):
            check(side["labels"], n=len(side["labels"]) + 1)                            # the game's label count


def test_decision_records_bind_their_inputs(monkeypatch, tmp_path):
    """Sol r5 1-2: on the smoke the record chain runs from disk (extension never extends; o2 decides from the smoke's
    games), and a later command given results other than the recorded ones stops."""
    import shop26_check as c26
    import shop26_readout as ro
    for name in ("BLOCK", "TRANCHE", "FIT", "PROBE", "_LOADED", "_SCAN"):
        monkeypatch.setattr(ro, name, getattr(ro, name))
    monkeypatch.setattr(ro, "_LOADED", {})
    ro.use_smoke()
    agents = list(c26.MODEL_SHA256)

    def row(d, blinds=5):
        el = d % 3 == 0
        return {"seed": d, "blinds": blinds, "s26_copier_held_any": 0, "s26_first_eligible_step": 4 if el else -1,
                "s26_stratum": "blueprint" if el else ""}
    deals = range(ro.SMOKE[0], ro.SMOKE[1] + 1)
    scan = {"results": [_syn(a, "AO26", [row(d) for d in deals]) for a in agents]}
    scan_b = {"results": [_syn(a, "AO26", [row(d, 6) for d in deals]) for a in agents]}
    data = {"scan": scan, "scan_b": scan_b}
    monkeypatch.setattr(c26, "load", data.__getitem__)
    ao = ro.scan_rows(["scan"], False)
    union, controls = ro.union_controls(ao, False)
    data["a2"] = {"results": [_syn(a, "AO2", [ao[(a, d)] for b, d in sorted(union + controls) if b == a])
                              for a in agents]}
    ext, o2 = str(tmp_path / "ext.json"), str(tmp_path / "o2.json")

    def run(*argv):
        monkeypatch.setattr(sys, "argv", ["shop26_readout.py", *argv])
        ro.main()
    run("extension", "--smoke", "--scan", "scan", "--ao2", "a2", "--record", ext)
    assert json.loads(Path(ext).read_text())["extend"] is False
    with pytest.raises(SystemExit):
        run("o2", "--smoke", "--scan", "scan_b", "--ao2", "a2", "--extension-record", ext, "--record", o2)
    run("o2", "--smoke", "--scan", "scan", "--ao2", "a2", "--extension-record", ext, "--record", o2)
    rec = json.loads(Path(o2).read_text())
    assert rec["reorder"] == "AO" and rec["inputs"]["scan"] == [["initial", ro.digest("scan")]]
    run("k-lists", "AO", "--smoke", "--scan", "scan", "--o2-record", o2, "--dir", str(tmp_path / "k"))
    with pytest.raises(SystemExit):
        run("k-lists", "AO", "--smoke", "--scan", "scan_b", "--o2-record", o2, "--dir", str(tmp_path / "k2"))
