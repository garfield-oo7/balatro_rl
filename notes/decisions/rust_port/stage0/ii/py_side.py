"""PROTOTYPE, Stage 0 item (ii), Python side (jackdaw 42404f6). Run:
    ~/.cache/jdvenvs/py-42404f6/bin/python -I notes/decisions/rust_port/stage0/ii/py_side.py
Builds the hand-play and shop-origin boards as live 42404f6 states (named game seeds S0II_*), writes each live
state's snapshot for Rust (`out/live_<board>.json`, live RNG kept: the Rust side builds its own NOPEEK board from it),
and records Python's own predictions in independent mode (`out/py_<board>.json`):
  T1  pure_score.Scorer in independent mode (set_rng_mode("independent", n)) for every combo of the hand, with each
      roll logged (key, value, stream state after the roll) and the thawed rng's final stream states;
  T2  (hand-play boards only) three successive real plays with jackdaw's own engine step on a copy of the live state
      whose rng is PseudoRandom("NOPEEK<n>"), the RNG carried across the plays; snapshot after each play.
NOPEEK seeds: 0, 1, 2 (what nopeek_check's sequence starts with) and 700001-700003. Reads only; writes only under ii/out/."""
from __future__ import annotations

import copy
import json
import pickle
import sys
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pyside  # noqa: E402  (loads upstream b347a14 exporter as tests.parity.*)
from py2rs import to_rust  # noqa: E402

sys.path.insert(0, str(pyside.SCRIPTS))
import pure_score  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402
from jackdaw.engine.actions import CashOut, GamePhase, PlayHand, SelectBlind  # noqa: E402
from jackdaw.engine.blind import Blind  # noqa: E402
from jackdaw.engine.card_factory import create_joker  # noqa: E402
from jackdaw.engine.game import step  # noqa: E402
from jackdaw.engine.rng import PseudoRandom  # noqa: E402
from jackdaw.engine.run_init import initialize_run  # noqa: E402
from jackdaw.engine.card_factory import RANK_LETTER, SUIT_LETTER  # noqa: E402

_RANK = {v: k for k, v in RANK_LETTER.items()}
_SUIT = {v: k for k, v in SUIT_LETTER.items()}

OUT = HERE / "out"
NOPEEK = [0, 1, 2, 700001, 700002, 700003]
ROLL_LOG: list = []


def _logged_random(self, key, min_val=None, max_val=None):
    v = PseudoRandom.random(self, key, min_val, max_val)
    if isinstance(key, str):
        pure_score.roll_counts[key] += 1
        ROLL_LOG.append([key, v, self.state.get(key)])
    return v


pure_score._CountingRandom.random = _logged_random  # noqa: SLF001  (log only; returns PseudoRandom's value)


def front(c) -> str:
    return f"{_SUIT[c.base.suit]}_{_RANK[c.base.rank]}"


def new_run(seed: str) -> dict:
    gs = initialize_run("b_red", 1, seed)
    gs["phase"], gs["blind_on_deck"] = GamePhase.BLIND_SELECT, "Small"
    return gs


def add_joker(gs: dict, key: str) -> None:
    j = create_joker(key)
    j.set_cost()
    gs["jokers"].append(j)
    j.add_to_deck(gs)


def set_hand(gs: dict, spec: list[tuple[str, str]]) -> None:
    """Move the named fronts into the hand (from deck or hand), the rest of the old hand back on the deck top."""
    pool = gs["deck"] + gs["hand"]
    chosen = []
    for f, enh in spec:
        c = next(c for c in pool if front(c) == f and c not in chosen)
        if enh:
            c.set_ability(enh)
        chosen.append(c)
    rest = [c for c in gs["hand"] if c not in chosen]
    gs["deck"] = [c for c in gs["deck"] if c not in chosen] + rest
    gs["hand"] = chosen


def hand_play_board(seed: str, jokers: list[str], hand: list[tuple[str, str]], boss: str | None = None) -> dict:
    gs = new_run(seed)
    if boss:                      # as upstream pyengine's force_boss op
        gs["round_resets"]["blind_choices"]["Boss"] = boss
        gs["blind_on_deck"] = "Boss"
    step(gs, SelectBlind())
    for k in jokers:
        add_joker(gs, k)
    set_hand(gs, hand)
    gs["blind"].chips = 10**9     # keep the round open for T2's three plays (no joker here reads blind.chips)
    return gs


def shop_state(seed: str) -> dict:
    gs = new_run(seed)
    step(gs, SelectBlind())
    gs["chips"] = 10_000          # the blind falls on the next play (named non-panel seed, prototype only)
    step(gs, PlayHand(card_indices=(0,)))
    step(gs, CashOut())
    assert gs["phase"] == GamePhase.SHOP, gs["phase"]
    return gs


def shop_origin_view(raw: dict, hand: list) -> dict:
    """scripted_shop.Valuation._view, verbatim in effect (scripted_shop.py:157-191)."""
    rr = raw["round_resets"]
    blind = Blind.create("bl_small", rr["ante"], scaling=raw.get("modifiers", {}).get("scaling", 1),
                         ante_scaling=raw["starting_params"].get("ante_scaling", 1.0))
    gs = pure_score.scoring_view(raw)
    gs.update(jokers=list(raw["jokers"]), blind=blind, hand_levels=raw["hand_levels"], hand_size=len(hand),
              probabilities=dict(raw.get("probabilities") or {"normal": 1}),
              hands_left=max(0, int(rr.get("hands", 4)) - 1), current_round_hands_played=0,
              discards_left=int(rr.get("discards", 3)), discards_used=0, chips=0)
    gs["hand"] = hand
    return gs, blind


def board_state_for_rust(raw: dict, hand: list, blind) -> dict:
    """The shop-origin board as a 42404f6 state to export: the shop state at selecting_hand with the sampled hand,
    the view's blind and fresh round counters. Prototype of item (iii)'s route, enough for the RNG test."""
    gs = copy.copy(raw)
    ids = {id(c) for c in hand}
    gs["deck"] = [c for c in raw["deck"] if id(c) not in ids]
    gs["hand"] = list(hand)
    gs["phase"] = GamePhase.SELECTING_HAND
    gs["blind"] = blind
    rr = raw["round_resets"]
    gs["current_round"] = {**raw["current_round"], "hands_left": int(rr.get("hands", 4)), "hands_played": 0,
                           "discards_left": int(rr.get("discards", 3)), "discards_used": 0}
    gs["chips"] = 0
    return gs


def all_combos(n: int) -> list[tuple[int, ...]]:
    return [c for k in range(1, min(5, n) + 1) for c in combinations(range(n), k)]


def t1(view: dict, hand: list) -> dict:
    res = {}
    combos = all_combos(len(hand))
    for n in NOPEEK:
        pure_score.set_rng_mode("independent", n)
        scorer = pure_score.Scorer(view, hand)
        rows = []
        for c in combos:
            ROLL_LOG.clear()
            r = scorer.score(c)
            final = {}
            for k, v, s in ROLL_LOG:
                final[k] = s
            rows.append({"combo": list(c), "hand_type": str(r.hand_type), "chips": r.chips, "mult": r.mult,
                         "total": r.total, "dollars": r.dollars_earned, "rolls": [list(x) for x in ROLL_LOG],
                         "final_streams": final, "creates": len(r.joker_creates), "destroyed": len(r.cards_destroyed)})
        res[str(n)] = rows
    pure_score.set_rng_mode("copy")
    return {"combos": [list(c) for c in combos], "by_seed": res}


def export(gs: dict) -> dict:
    return pyside.canon.to_json_compatible(pyside.py_export.export_state(gs))


def t2(live: dict) -> dict:
    res = {}
    for n in NOPEEK:
        saved = card_module._sort_id_counter
        gs = pickle.loads(pickle.dumps(live))
        gs["rng"] = PseudoRandom(f"NOPEEK{n}")
        plays = []
        for p in range(3):
            if gs["phase"] != GamePhase.SELECTING_HAND:
                break
            ids = [c.sort_id for c in gs["hand"][:5]]
            ROLL_LOG.clear()
            gs["rng"].__class__ = pure_score._CountingRandom   # log the real play's rolls too
            step(gs, PlayHand(card_indices=tuple(range(min(5, len(gs["hand"]))))))
            gs["rng"].__class__ = PseudoRandom
            snap = export(gs)
            plays.append({"played_sort_ids": ids, "rolls": [list(x) for x in ROLL_LOG], "last_score": snap["sim"]["last_score"],
                          "rng": snap["rng"], "phase": snap["phase"], "dollars": snap["game"]["dollars"],
                          "hand_sort_ids": [c["sort_id"] for c in snap["areas"]["hand"]]})
        card_module._sort_id_counter = saved
        res[str(n)] = plays
    return res


LUCKY_HEARTS = [("H_A", "m_lucky"), ("H_K", "m_lucky"), ("H_Q", "m_lucky"), ("H_J", "m_lucky"), ("H_T", "m_lucky"),
                ("H_9", "m_lucky"), ("S_9", ""), ("C_2", "m_lucky")]
FACES_EIGHTS = [("H_K", ""), ("H_Q", "m_glass"), ("D_8", "m_glass"), ("H_8", ""), ("S_8", "m_lucky"), ("C_J", ""),
                ("S_K", ""), ("H_J", "m_glass")]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    boards = {
        "HP1": dict(seed="S0II_1", jokers=["j_misprint", "j_bloodstone", "j_space"], hand=LUCKY_HEARTS),
        "HP2": dict(seed="S0II_1", jokers=["j_misprint", "j_bloodstone", "j_space", "j_oops"], hand=LUCKY_HEARTS),
        "HP3": dict(seed="S0II_3", jokers=["j_business", "j_reserved_parking", "j_8_ball", "j_bloodstone"], hand=FACES_EIGHTS),
        "HP4": dict(seed="S0II_3", jokers=["j_business", "j_reserved_parking", "j_8_ball", "j_bloodstone", "j_oops", "j_oops"],
                    hand=FACES_EIGHTS),
        "HP5": dict(seed="S0II_4", jokers=["j_reserved_parking", "j_baron", "j_misprint"], boss="bl_hook",
                    hand=[("H_K", ""), ("S_K", ""), ("D_K", ""), ("C_K", ""), ("H_Q", "m_lucky"), ("S_Q", ""), ("H_2", ""), ("S_3", "")]),
    }
    manifest = {}
    for name, b in boards.items():
        gs = hand_play_board(b["seed"], b["jokers"], b["hand"], b.get("boss"))
        live = export(gs)
        (OUT / f"live_{name}.json").write_text(json.dumps(to_rust(live)))
        view = pure_score.scoring_view(copy.deepcopy(gs))     # = diagnose_hand_play.prepare_state (baselines' route)
        out = {"kind": "hand-play", "hand_sort_ids": [c.sort_id for c in gs["hand"]], "t1": t1(view, view["hand"]), "t2": t2(gs)}
        (OUT / f"py_{name}.json").write_text(json.dumps(out))
        manifest[name] = {**b, "normal": gs["probabilities"]["normal"]}
        print(name, "done", flush=True)
    import numpy as np
    for name, seed, jokers, sample_seed in (("SO1", "S0II_2", ["j_misprint", "j_bloodstone", "j_space", "j_business", "j_oops"], 700001),
                                            ("SO2", "S0II_2", ["j_misprint", "j_bloodstone", "j_space", "j_8_ball"], 700002)):
        raw = shop_state(seed)
        for k in jokers:
            add_joker(raw, k)
        rng = np.random.default_rng(sample_seed)
        idx = rng.permutation(len(raw["deck"]))[:8]
        hand = [raw["deck"][i] for i in idx]
        for c in hand[:5]:                     # make most of the sample Lucky so lucky_mult / lucky_money roll
            c.set_ability("m_lucky")
        view, blind = shop_origin_view(raw, hand)
        board = board_state_for_rust(raw, hand, blind)
        (OUT / f"live_{name}.json").write_text(json.dumps(to_rust(export(board))))
        (OUT / f"shop_live_{name}.json").write_text(json.dumps(to_rust(export(raw))))
        out = {"kind": "shop-origin", "hand_sort_ids": [c.sort_id for c in hand], "t1": t1(view, hand), "t2": {}}
        (OUT / f"py_{name}.json").write_text(json.dumps(out))
        manifest[name] = {"seed": seed, "jokers": jokers, "sample_seed": sample_seed, "normal": raw["probabilities"]["normal"],
                          "hand": [front(c) + ("*" if c.center_key == "m_lucky" else "") for c in hand]}
        print(name, "done", flush=True)
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
