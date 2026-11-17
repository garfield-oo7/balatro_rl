"""shop09 build step 1: runtime facts on the official jackdaw 0.2.3 wheel (evaluation route), no code change.

Usage (Mac, official-wheel venv, from a checkout's scripts/ directory on sys.path):
    ~/jru/venvs/py-rust023/bin/python -I step1_facts.py <repo>/scripts > step1_facts.txt

Seeds 909001-909099 with seed prefix "S9F" (non-panel; the panel is EVAL 100000-100299). The env is the shop04c
evaluation stack (evaluate.make_env: honest_menu, discard_menu, actions 640, shop_actions).

Sections:
 A. Gate-F lifecycle per boss (The Wheel, The House, The Mark, The Fish): the in-blind observation, a face-down discard
    (histogram bits, L4), the first observation after the blind is won (round_eval), cash-out (shop), and the terminal
    observation of a loss under the boss.
 B. Disables: Luchador sold during each of the four bosses; Chicot held when each boss is selected.
 C. One example state per leak: L1 deck order in the discard menu, L2 Acorn joker order in previews, L3 exact
    draw-pile tallies, L5 Stone base in card rows and tallies, L6 times_played in card rows, S9 table RNG seeded by
    the deal.
"""
from __future__ import annotations

import json
import sys

import numpy as np

sys.path.insert(0, sys.argv[1])
import evaluate  # noqa: E402
from balatro_wrappers import run_wrapper_of  # noqa: E402
from discard_menu import compute_discard_menu  # noqa: E402
from hand_features import features_from  # noqa: E402
from honest_view import compute_honest_features, score_bounds  # noqa: E402
from jackdaw.env.balatro_env import _rust_view  # noqa: E402
from rust_score import game_from_dict, game_to_dict  # noqa: E402
from rust_view import adapt  # noqa: E402

GATED = ["bl_wheel", "bl_house", "bl_mark", "bl_fish"]
PLAY, DISCARD, SELECT, SKIP, CASH, SELLJ, SKIPPACK = 0, 1, 2, 3, 4, 9, 7
HIST = slice(159, 211)


def mk():
    return evaluate.make_env(honest_menu=True, discard_menu=True, actions=640, shop_actions=True, seed_prefix="S9F")


def parts(env):
    rw = run_wrapper_of(env)
    return rw, rw.env


def legal(env, t):
    _, base = parts(env)
    mask = env.action_masks()
    return [i for i, fa in enumerate(base._action_table) if int(fa.action_type) == t and mask[i]]  # noqa: SLF001


def take(env, t, pick=0):
    idx = legal(env, t)
    if not idx:
        raise RuntimeError(f"no legal action of type {t}")
    return env.step(idx[pick])


def game(env):
    return parts(env)[1].live_game


def state(env, obs, label):
    g = game(env)
    b = g.blind
    hand = list(g.hand) if str(g.phase).endswith("selecting_hand") or "selecting_hand" in str(g.phase) else []
    try:
        hand = list(g.hand)
    except Exception:  # noqa: BLE001
        hand = []
    deck, disc = list(g.deck), list(g.discard_pile)
    hs = obs["hand_summary"]
    gl = obs["global"]
    tally_rank = float(np.sum(hs[28:41]) * 4)
    return {"label": label, "phase": str(g.phase), "blind_key": b.key if b else None, "disabled": bool(b.disabled) if b else None,
            "hand_n": len(hand), "hand_face_down": sum(c.face_down for c in hand), "deck_n": len(deck), "discard_n": len(disc),
            "deck_back_facing": sum(c.face_down for c in deck), "discard_back_facing": sum(c.face_down for c in disc),
            "hs45_pile": round(float(hs[45]) * 52, 3), "tally_rank_count": round(tally_rank, 3),
            "hist_bits": int(np.count_nonzero(gl[HIST])), "outs_prox": [round(float(x), 4) for x in gl[227:232]],
            "menu_discard_nonzero": int(np.count_nonzero(obs["menu_discard"])), "hs60_facedown": float(hs[60])}


def advance_to_boss(env, seed, key, pre=None):
    obs, _ = env.reset(seed=seed)
    g = game(env)
    g._g.apply_setup(json.dumps({"op": "force_boss", "key": key}))  # noqa: SLF001
    if pre:
        pre(g)
    # force_boss puts the Boss on deck at once (jackdaw-core debug.rs:449-452): the next SelectBlind enters it
    obs, *_ = take(env, SELECT)
    return obs


def section_a():
    print("== A. gate-F lifecycle on the official wheel ==")
    for n, key in enumerate(GATED):
        env = mk()
        seed = 909001 + n
        obs = advance_to_boss(env, seed, key)
        print(json.dumps(state(env, obs, f"{key} seed {seed}: first in-blind obs")))
        g = game(env)
        hidden = [i for i, c in enumerate(g.hand) if c.face_down]
        _, base = parts(env)
        mask = env.action_masks()
        one = [i for i, fa in enumerate(base._action_table)  # noqa: SLF001
               if int(fa.action_type) == DISCARD and mask[i] and len(fa.card_target) == 1 and fa.card_target[0] in hidden]
        if one:
            before = obs["global"][HIST].copy()
            hid_card = g.hand[base._action_table[one[0]].card_target[0]]  # noqa: SLF001
            obs, *_ = env.step(one[0])
            after = obs["global"][HIST]
            print(json.dumps({**state(env, obs, f"{key}: after discarding one face-down card"),
                              "discarded": f"{hid_card.rank} of {hid_card.suit} (face_down={hid_card.face_down})",
                              "hist_bits_changed": int(np.count_nonzero(before != after))}))
        else:
            print(json.dumps({"label": f"{key}: no single face-down discard legal", "hidden": hidden}))
        g = game(env)
        g._g.debug_set("chips", float(g.blind.chips) + 1)  # noqa: SLF001  (the next play wins the blind)
        obs, *_ = take(env, PLAY)
        print(json.dumps(state(env, obs, f"{key}: first obs after the blind is won")))
        obs, *_ = take(env, CASH)
        print(json.dumps(state(env, obs, f"{key}: first obs after cash-out")))
        # loss under the same boss
        env = mk()
        obs = advance_to_boss(env, seed + 50, key)
        g = game(env)
        g._g.debug_set("hands", 1.0)  # noqa: SLF001
        g._g.debug_set("chips", 0.0)  # noqa: SLF001
        obs, _r, term, trunc, info = take(env, PLAY)
        print(json.dumps({**state(env, obs, f"{key} seed {seed + 50}: terminal obs of a loss"), "terminated": bool(term),
                          "truncated": bool(trunc), "won_flag": bool(info.get("run/won", False))}))


def section_b():
    print("== B. disables ==")
    for n, key in enumerate(GATED):
        env = mk()
        seed = 909011 + n
        obs = advance_to_boss(env, seed, key, pre=lambda g: g._g.debug_add("j_luchador", None, None))  # noqa: SLF001
        print(json.dumps(state(env, obs, f"{key} seed {seed}: with Luchador, before the sale")))
        _, base = parts(env)
        jk = list(game(env).jokers)
        li = next(i for i, j in enumerate(jk) if "luchador" in j.key)
        idx = [i for i in legal(env, SELLJ) if base._action_table[i].entity_target == li]  # noqa: SLF001
        obs, *_ = env.step(idx[0])
        print(json.dumps(state(env, obs, f"{key}: after selling Luchador")))
        env = mk()
        obs = advance_to_boss(env, seed + 20, key, pre=lambda g: g._g.debug_add("j_chicot", None, None))  # noqa: SLF001
        print(json.dumps(state(env, obs, f"{key} seed {seed + 20}: Chicot held at selection")))


def section_c():
    print("== C. one example per leak ==")
    # L1: the discard menu depends on the draw pile's order
    for seed in range(909031, 909061):
        env = mk()
        obs, _ = env.reset(seed=seed)
        obs, *_ = take(env, SELECT)
        obs, *_ = take(env, PLAY, pick=0)      # one play, so the discards-left memo is set
        if "selecting_hand" not in str(game(env).phase) or not np.count_nonzero(obs["menu_discard"]):
            continue
        g = game(env)
        _, base = parts(env)
        table = base._action_table  # noqa: SLF001
        b = score_bounds(g, "selecting_hand")
        m0 = compute_discard_menu(g, "selecting_hand", b, table, 640, memo=int(g.discards_left))
        d = game_to_dict(g)
        d["areas"]["deck"] = list(reversed(d["areas"]["deck"]))
        g2 = game_from_dict(d)
        m1 = compute_discard_menu(g2, "selecting_hand", score_bounds(g2, "selecting_hand"), table, 640, memo=int(g.discards_left))
        print(json.dumps({"leak": "L1", "seed": seed, "obs_equals_recompute": bool(np.array_equal(m0[0], obs["menu_discard"])),
                          "slots_nonzero": int(np.count_nonzero(m0[0])),
                          "menu_discard_differs_after_reversing_deck": bool(not np.array_equal(m0[0], m1[0])),
                          "ratio_differs": bool(not np.array_equal(m0[1], m1[1])),
                          "max_abs_ratio_diff": float(np.max(np.abs(m0[1] - m1[1])))}))
        break
    # L2: Acorn: previews use the hidden joker order
    env = mk()
    obs = advance_to_boss(env, 909071, "bl_final_acorn",
                          pre=lambda g: [g._g.debug_add(k, None, None) for k in ("j_blueprint", "j_joker", "j_cavendish")])  # noqa: SLF001
    g = game(env)
    jk = list(g.jokers)
    b0 = score_bounds(g, "selecting_hand")
    d = game_to_dict(g)
    orders = []
    for perm in ([0, 1, 2], [1, 0, 2], [2, 1, 0], [0, 2, 1]):
        dd = json.loads(json.dumps(d))
        dd["areas"]["jokers"] = [d["areas"]["jokers"][i] for i in perm]
        g2 = game_from_dict(dd)
        b = score_bounds(g2, "selecting_hand")
        orders.append({"order": [dd["areas"]["jokers"][i]["center"] for i in range(3)], "best_low": max(x[1] for x in b[1]),
                       "best_high": max(x[2] for x in b[1])})
    print(json.dumps({"leak": "L2", "joker_face_down": [j.face_down for j in jk] if hasattr(jk[0], "face_down") else "n/a",
                      "live_order": [j.key for j in jk], "live_best_low": max(x[1] for x in b0[1]), "by_order": orders}))
    # L3: exact draw-pile tallies under The House (every first-deal card face down): exchange a face-down hand card with an undrawn card
    env = mk()
    obs = advance_to_boss(env, 909081, "bl_house")
    g = game(env)
    hid = [i for i, c in enumerate(g.hand) if c.face_down]
    if hid:
        d = game_to_dict(g)
        h = d["areas"]["hand"][hid[0]]
        j = next(k for k, c in enumerate(d["areas"]["deck"]) if c["base"]["value"] != h["base"]["value"])
        dk = d["areas"]["deck"][j]
        for f in ("base", "front"):
            h[f], dk[f] = dk[f], h[f]
        g2 = game_from_dict(d)
        f0 = compute_honest_features(g, "selecting_hand", score_bounds(g, "selecting_hand"))
        f1 = compute_honest_features(g2, "selecting_hand", score_bounds(g2, "selecting_hand"))
        o0 = _rust_view(g._g.env_view("vanilla", True))[0].global_context  # noqa: SLF001
        o1 = _rust_view(g2._g.env_view("vanilla", True))[0].global_context  # noqa: SLF001
        print(json.dumps({"leak": "L3", "face_down_in_hand": len(hid), "tallies_differ": bool(not np.array_equal(f0[28:45], f1[28:45])),
                          "outs_prox_differ": bool(not np.array_equal(o0[227:232], o1[227:232])),
                          "rows_equal_otherwise_hand_card": bool(np.array_equal(
                              _rust_view(g._g.env_view("vanilla", True))[0].hand_cards,  # noqa: SLF001
                              _rust_view(g2._g.env_view("vanilla", True))[0].hand_cards))}))  # noqa: SLF001
    # L5: a Stone's hidden base in card rows and tallies
    env = mk()
    obs, _ = env.reset(seed=909091)
    obs, *_ = take(env, SELECT)
    g = game(env)
    d = game_to_dict(g)
    d["areas"]["hand"][0]["center"] = "m_stone"
    d["areas"]["deck"][0]["center"] = "m_stone"
    alt = json.loads(json.dumps(d))
    # the hand Stone takes the base of a deck card of another rank (and vice versa): only its hidden base changes
    h0 = alt["areas"]["hand"][0]
    j = next(k for k, c in enumerate(alt["areas"]["deck"]) if k > 0 and c["base"]["id"] != h0["base"]["id"])
    for f in ("base", "front"):
        h0[f], alt["areas"]["deck"][j][f] = alt["areas"]["deck"][j][f], h0[f]
    ga, gb = game_from_dict(d), game_from_dict(alt)
    ra = _rust_view(ga._g.env_view("vanilla", True))[0].hand_cards[0]  # noqa: SLF001
    rb = _rust_view(gb._g.env_view("vanilla", True))[0].hand_cards[0]  # noqa: SLF001
    ta = features_from(ga.deck, [adapt(c) for c in ga.hand], None)
    print(json.dumps({"leak": "L5", "stone_row_cols_differ": [int(i) for i in np.nonzero(ra != rb)[0]],
                      "row_a": [round(float(x), 4) for x in ra], "row_b": [round(float(x), 4) for x in rb],
                      "deck_n": len(list(ga.deck)), "deck_stones": sum(1 for c in ga.deck if c.key == "m_stone"),
                      "rank_tally_count_incl_stone_base": round(float(np.sum(ta[28:41]) * 4), 3)}))
    # L6: times_played in card rows
    d2 = game_to_dict(g)
    d2["areas"]["hand"][0]["base"]["times_played"] = 3
    r0 = _rust_view(g._g.env_view("vanilla", True))[0].hand_cards[0]  # noqa: SLF001
    r1 = _rust_view(game_from_dict(d2)._g.env_view("vanilla", True))[0].hand_cards[0]  # noqa: SLF001
    print(json.dumps({"leak": "L6", "cols_differ": [int(i) for i in np.nonzero(r0 != r1)[0]],
                      "col11": [float(r0[11]), float(r1[11])]}))
    # S9: the table RNG is seeded by the deal at a seeded reset
    states = []
    for seed in (909095, 909095, 909096):
        env = mk()
        env.reset(seed=seed)
        _, base = parts(env)
        states.append(base._np_rng.bit_generator.state["state"]["state"])  # noqa: SLF001
    fresh = np.random.default_rng(909095).bit_generator.state["state"]["state"]
    print(json.dumps({"leak": "S9", "same_seed_same_rng": states[0] == states[1], "other_seed_differs": states[0] != states[2],
                      "equals_default_rng(deal)_after_reset_enumeration": "see compat_env.py:216-221",
                      "fresh_default_rng_matches_post_reset": states[0] == fresh}))


if __name__ == "__main__":
    for f in (section_a, section_b, section_c):
        try:
            f()
        except Exception as e:  # noqa: BLE001
            import traceback
            print(f"!! {f.__name__} failed: {e!r}")
            traceback.print_exc(file=sys.stdout)
