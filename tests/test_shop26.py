"""shop26 Stage B (notes/decisions/rust_port/shop26/stageB_prereg.md): the estimator's state-seeded entry point, AO2,
rule K, the shadow recorder and the label recorder. Fixture games use deals 972010-972029 (plan section 11)."""
from __future__ import annotations

import copy
import hashlib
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

    def never(nd, orders):
        raise AssertionError("protect_live must not score candidates")
    dec = jor.decide_v2(d, scorer=never)
    assert dec.row["protect_live"] == 1 and dec.row["chosen"] == "live"


def test_face_down_guard(exits):
    d = _with(_late(exits), ["j_cavendish", "j_blueprint", "j_joker"])
    d["areas"]["jokers"][2]["facing"] = "back"
    with pytest.raises(AssertionError):
        jor.decide_v2(d)                                                 # Antes 3-8: fail closed, as AO
    d["round_resets"] = dict(d["round_resets"], ante=2)
    dec = jor.decide_v2(d)
    assert dec.row["unsupported"] == "hidden" and dec.row["chosen"] == "live"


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
    return {(arm, deal): _play(model_flags, arm, deal)[0] for deal in K_DEALS for arm in ("AO2", "KkAO2", "KfAO2")}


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
            rb = s26.Rebuilt(flags, d, lab["rebuild"])          # the probe tool's route restores the decision
            assert s26.obs_sha(rb.obs) == lab["obs_sha"]
            assert np.flatnonzero(rb.mask()).tolist() == lab["mask_true"]
            assert s26.table_rows(rb.table()) == [tuple(x) if isinstance(x, list) else x for x in lab["table"]]
        assert row["s26_side"]["labels"] == k_games[("KkAO2", deal)]["s26_side"]["labels"]


def test_kk_masks_the_bought_copier(k_games):
    kk, kf = k_games[("KkAO2", 972025)], k_games[("KfAO2", 972025)]
    assert kk["kk_lifts"] == 0 and kf["kk_masked_steps"] == 0
    assert kk["kk_masked_steps"] > 0 or kk["k_copier_removed"] == 1
