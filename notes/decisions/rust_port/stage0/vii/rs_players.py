"""PROTOTYPE, Stage 0 item (vii), Rust side: greedy and greedy-discard on Rust jackdaw 0.2.3, the decision rule of
pre-rust-port scripts/baselines.py ScriptedPlayer read line by line:
  - selecting_hand: candidate combos = every 1..5-card combo of the hand indices in itertools order (the 42404f6 table
    order, gymnasium_wrapper._card_combos, k ascending), only those holding Cerulean Bell's forced card;
    score = preview_play(combo).total on the live game (a clone carrying the live RNG: copy mode);
    best = first strict maximum (best_play's `s > best_s`, start -1).
    greedy: play best. greedy-discard: play if best >= blind.chips - chips or discards_left == 0; else keep = best's
    cards among scoring_cards(best) if at least 2, discard the first 5 hand indices not kept (pick_discard: if that
    discard lacks the forced card, the closest offered discard by (overlap - extra, -len), first maximum).
  - other phases: the first legal action of CashOut, SelectBlind, NextRound, SkipPack in that order (PHASE_PREFERENCE);
    else the first legal action that is not Sort/Swap (never reached in these runs; it is logged).
  - an episode ends at game_over, a win (`won`), or 600 steps (make_base_env's max_steps).
Option --hook-off: score previews with The Hook disabled on the clone (the plan's honest/legacy view edit).
Game seed: str(seed), as BalatroGymnasiumEnv.reset does (gymnasium_wrapper.py:257-258). Run:
    ~/.cache/jdvenvs/py-rust023/bin/python -I notes/decisions/rust_port/stage0/vii/rs_players.py [--hook-off] [kinds...]
Writes vii/out/rs_<kind>[_hookoff].json."""
from __future__ import annotations

import json
import sys
import time
from itertools import combinations
from pathlib import Path

from jackdaw.core import Game
from jackdaw.engine import actions as A

HERE = Path(__file__).resolve().parent
SEEDS = list(range(700001, 700031))
MAX_DISCARD = 5
PREF = (A.CashOut, A.SelectBlind, A.NextRound, A.SkipPack)
IDLE = (A.SortHand, A.SwapHandLeft, A.SwapHandRight, A.SwapJokersLeft, A.SwapJokersRight)
FULL_COMBO_BUDGET = 218
HOOK_OFF = "--hook-off" in sys.argv


def combos_of(n: int) -> list[tuple[int, ...]]:
    return [c for k in range(1, min(5, n) + 1) for c in combinations(range(n), k)]


def forced_index(g: Game) -> int | None:
    for i, c in enumerate(g.hand):
        if c.ability.get("forced_selection"):
            return i
    return None


def scorer(g: Game):
    if not HOOK_OFF or g.blind is None or g.blind.key != "bl_hook":
        return g
    d = g.to_dict()
    d["blind"]["disabled"] = True
    b = g.clone()
    b.replace_state(d)
    return b


TOTALS: list = []


def best_play(g: Game, combos) -> tuple[tuple[int, ...], float]:
    board = scorer(g)
    best, best_s = combos[0], -1
    TOTALS.clear()
    for c in combos:
        s = board.preview_play(c).total
        TOTALS.append([list(c), s])
        if s > best_s:
            best, best_s = c, s
    return best, best_s


def hand_action(g: Game, kind: str, notes: list) -> object:
    n = len(g.hand)
    all_c = combos_of(n)
    if len(all_c) > FULL_COMBO_BUDGET:
        notes.append(f"{n}-card hand: {len(all_c)} combos > {FULL_COMBO_BUDGET}, 42404f6 subsamples with the env rng")
    forced = forced_index(g)
    ok = [c for c in all_c if forced is None or forced in c]
    best, s = best_play(g, ok)
    if kind == "greedy":
        return A.PlayHand(card_indices=best), s
    need = g.blind.chips - g.chips
    if s >= need or g.discards_left == 0:
        return A.PlayHand(card_indices=best), s
    sc = g.scoring_cards(best)
    scoring = set(sc[1]) if sc else set()
    keep = tuple(i for i in best if i in scoring)
    if len(keep) < 2:
        keep = ()
    disc = tuple(i for i in range(n) if i not in keep)[:MAX_DISCARD]
    if forced is None or forced in disc:
        return A.Discard(card_indices=disc), s
    want = set(disc)
    c = max(ok, key=lambda k: (len(want & set(k)) - len(set(k) - want), -len(k)))
    notes.append("closest discard (forced card)")
    return A.Discard(card_indices=c), s


def act(g: Game, kind: str, notes: list):
    legal = g.legal_actions()
    types = {type(a) for a in legal}
    if A.PlayHand in types:
        return hand_action(g, kind, notes)
    for t in PREF:
        for a in legal:
            if type(a) is t:
                return a, None
    for a in legal:
        if type(a) not in IDLE:
            notes.append(f"fallback {type(a).__name__}")
            return a, None
    return legal[0], None


def record(g: Game, a) -> dict:
    hand = g.hand
    ph = g.phase.value
    cards = [hand[i].front for i in getattr(a, "card_indices", ()) or ()]
    return {"phase": ph, "ante": g.ante, "blind": g.blind.key if (g.blind is not None and ph == "selecting_hand") else None,
            "hand": [c.front for c in hand], "chips": float(g.chips), "dollars": int(g.dollars),
            "hands_left": int(g.hands_left), "discards_left": int(g.discards_left), "action": [type(a).__name__, cards]}


def run(kind: str) -> list[dict]:
    out = []
    for sd in SEEDS:
        g = Game.new("b_red", 1, str(sd))
        steps, notes, t0 = [], [], time.perf_counter()
        while g.phase.value != "game_over" and not g.won and len(steps) < 600:
            TOTALS.clear()
            a, s = act(g, kind, notes)
            rec = record(g, a)
            rec["best"], rec["totals"] = s, (list(TOTALS) if s is not None else None)
            steps.append(rec)
            g.step(a)
        out.append({"seed": sd, "game_seed": g.seed, "steps": steps, "notes": sorted(set(notes)), "end": {
            "phase": g.phase.value, "ante": g.ante, "chips": float(g.chips), "dollars": int(g.dollars), "won": bool(g.won)},
            "seconds": round(time.perf_counter() - t0, 2)})
        print(kind, sd, len(steps), out[-1]["seconds"], flush=True)
    return out


def main() -> None:
    (HERE / "out").mkdir(exist_ok=True)
    kinds = [k for k in sys.argv[1:] if not k.startswith("--")] or ["greedy", "greedy-discard"]
    for kind in kinds:
        (HERE / "out" / f"rs_{kind}{'_hookoff' if HOOK_OFF else ''}.json").write_text(json.dumps(run(kind)))


if __name__ == "__main__":
    main()
