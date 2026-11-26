"""Why do run07 + scripted shop C runs end? A post-mortem of the blind each panel game dies on.

Replays each recorded game of run07_sK with shop arm C exactly (the controller and the model are
deterministic, so the action sequence reproduces; checked against runs.csv), then, at the blind
the run dies on, asks whether it could have been cleared:

  counterfactuals   from the fatal blind's first hand, on the same deck order, other hand players
                    play that blind and stop when it resolves: best-combo greedy, lookahead
                    (baselines.py), and run07 itself sampled 8 times (torch seeded)
  board ceiling     the board on random draws under the real blind (boss debuffs applied):
                    32 sampled hands, best structural combo each; mean x hands / target, and the
                    chance that `hands` random hands add up to the target (no discards)
  readouts          blind and boss, share of the target scored, best-combo rate in the fatal
                    blind, discards left unused, dollars, empty joker slots, xMult jokers held

Labels (pre-registered in notes/decisions/shop_baseline.tsv): in reach (greedy or lookahead
clears, or run07 sampled clears >= 2 of 8); out of reach with a weak board (P < 0.5); out of
reach with a strong board (P >= 0.5).

Usage:
    .balatro/bin/python scripts/failure_analysis.py --seeds 10 --models run07_s1      # smoke
    .balatro/bin/python scripts/failure_analysis.py --workers 12                       # 3 x 300 panel games
    .balatro/bin/python scripts/failure_analysis.py --run run08 --workers 12           # run08 (entry 27)
    .balatro/bin/python scripts/failure_analysis.py --run run10 --workers 2            # run10: its own env (scripted_shop.recipe_flags)
    .balatro/bin/python scripts/failure_analysis.py --run lookahead --workers 6        # lookahead + C (teacher01 readout 10): step-0 env, no sampled counterfactual
Writes data/jackdaw_<installed commit>/failure_analysis/<agent>+shopC.csv and prints the summary (summary.txt for
run07, summary_<run>.txt otherwise), with the run08 pre-registration's per-band readouts (`bands`).
"""
from __future__ import annotations

import argparse
import csv
import enum
import math
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import raw_files as rf  # noqa: E402
import scripted_shop as ss  # noqa: E402
from reevaluate import data_dir  # noqa: E402
from balatro_wrappers import GAME_OVER_PHASE, PLAYING_PHASE, run_wrapper_of  # noqa: E402
from baselines import ScriptedPlayer, best_play  # noqa: E402
from diagnose_hand_play import prepare_state  # noqa: E402
from evaluate import make_env  # noqa: E402
from hand_features import structural_combos  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402
from pure_score import Scorer  # noqa: E402
from shop_analysis import joker_type  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = data_dir() / "failure_analysis"
RUNS = data_dir() / "shop_baseline"
N_SAMPLED, N_CEILING, N_RESAMPLE = 8, 32, 4000
SCRIPTED = ("lookahead", "greedy")                 # scripted hand players (lookahead_shop_panel.py), analysed as an "agent"
STEP0 = ROOT / "data" / "jackdaw_ca0c061" / "step0_lookahead_shopC" / "per_seed.csv"   # recorded on ca0c061 only (jackdaw upgrade plan F.2)


def env_flags(agent: str) -> dict:
    """evaluate.make_env flags of the env an agent's games were played in: a network's recipe env (honest menu plus
    scripted_shop.recipe_flags), or for a scripted player the plain RunWrapper of the step-0 panel."""
    if agent in SCRIPTED:
        return {"honest_menu": False}
    return {"honest_menu": True, **ss.recipe_flags(agent)}


def scripted_recorded(kind: str) -> dict:
    """The step-0 panel's recorded + C rows of a scripted player, by seed (the replay check's reference)."""
    from reevaluate import jackdaw_commit
    if jackdaw_commit() != "ca0c061":
        print(f"CAVEAT: the step-0 lookahead games were recorded on jackdaw ca0c061, this is {jackdaw_commit()}: "
              "the lookahead side of every pairing crosses versions until the step-0 panel is replayed here", file=sys.stderr)
    return {int(r["seed"]): r for r in csv.DictReader(open(STEP0)) if r["player"] == kind and r["arm"] == "C"}


class Recorder:
    """Forwards to the env and records every action index, the action itself (jackdaw's FactoredAction:
    type and targets, the same in every recipe's table) and the step each blind starts at."""

    def __init__(self, env) -> None:
        self.env = env
        self.actions: list[int] = []
        self.facts: list = []                          # env.action_table[a] per step (None past the table: a dead end)
        self.starts: list[tuple[int, str]] = []        # (actions taken before the blind's first hand, blind name)
        self.sales_outside_shop = 0                    # SellJoker / SellConsumable outside ss.SHOP_PHASES (teacher01 readout 5)

    def __getattr__(self, name):
        return getattr(self.env, name)

    def reset(self, **kw):
        self.actions, self.facts, self.starts = [], [], []
        self.sales_outside_shop = 0
        out = self.env.reset(**kw)
        self._mark(None)
        return out

    def step(self, a):
        prev = self.env._phase()  # noqa: SLF001
        self.actions.append(int(a))
        table = self.env.action_table
        self.facts.append(table[int(a)] if int(a) < len(table) else None)
        fa = self.facts[-1]
        if fa is not None and prev not in ss.SHOP_PHASES and ActionType(fa.action_type).name in ("SellJoker", "SellConsumable"):
            self.sales_outside_shop += 1
        out = self.env.step(a)
        self._mark(prev)
        return out

    def _mark(self, prev) -> None:
        if self.env._phase() == PLAYING_PHASE and prev != PLAYING_PHASE:  # noqa: SLF001
            self.starts.append((len(self.actions), getattr(self.env.raw_state.get("blind"), "name", "?")))


def slot_of(env, fa) -> int:
    """Index of the FactoredAction `fa` in the env's current table. jackdaw cuts tables at random with the
    env's own rng, not the game's: a table past MAX_ACTIONS (500 slots: ~0.24% of run07's steps; run10: 640)
    and, per card-select type, a hand of 9+ cards past 218 combos. So an index from one recipe's env can name
    another action in another's, and once one env has cut a table their rngs differ and a hand of 9+ cards
    can be offered different combos. The game is the same, so `fa` is legal: if it is not offered, it is put
    in the table for this step (counted in env.forced_steps)."""
    table = env.action_table
    for i, t in enumerate(table):
        if t == fa:
            return i
    i = min(len(table), int(env.action_space.n) - 1)
    table[i:i + 1] = [fa]                              # jackdaw's live list, rebuilt at the next step
    env.forced_steps = getattr(env, "forced_steps", 0) + 1
    return i


TABLE_CUTS = [0]       # run10 readout 7: tables jackdaw cut at random past MAX_ACTIONS during the analysed panel game


def _install_cut_counter() -> None:
    """Count jackdaw's random table cuts past MAX_ACTIONS (not the 218-combo cuts per card-select type). Calls
    through to the original, so play is unchanged."""
    import jackdaw.env.gymnasium_wrapper as jw
    if getattr(jw._subsample, "_counts_cuts", False):  # noqa: SLF001
        return
    orig = jw._subsample  # noqa: SLF001

    def counted(items, budget, rng):
        if budget == jw.MAX_ACTIONS and len(items) > budget:
            TABLE_CUTS[0] += 1
        return orig(items, budget, rng)
    counted._counts_cuts = True
    jw._subsample = counted  # noqa: SLF001


def canon(v, d=0):
    """Game state as plain values, for comparing two replays of one game. sort_id is left out: jackdaw's card
    counter is process-wide and never reset, so two replays in one process differ by a constant offset."""
    if d > 14:
        return repr(v)
    if isinstance(v, enum.Enum):
        return str(v)
    if isinstance(v, (int, float, str, bool, type(None))):
        return v
    if isinstance(v, dict):
        return tuple(sorted(((str(k), canon(x, d + 1)) for k, x in v.items()), key=lambda t: t[0]))
    if isinstance(v, (list, tuple)):
        return tuple(canon(x, d + 1) for x in v)
    if isinstance(v, (set, frozenset)):
        return tuple(sorted(repr(canon(x, d + 1)) for x in v))
    if hasattr(v, "__dict__"):
        return type(v).__name__, canon({k: x for k, x in vars(v).items() if k != "sort_id"}, d + 1)
    if hasattr(v, "__slots__"):
        return type(v).__name__, tuple((s, canon(getattr(v, s, None), d + 1)) for s in v.__slots__)
    return repr(v)


def same_game(e1, e2) -> list[str]:
    """raw_state keys that differ between two envs (the game's PseudoRandom included), plus 'sort_id order' if the
    card counters differ by more than one offset; [] means the same game state."""
    a, b = e1.raw_state, e2.raw_state
    keys = [k for k in sorted(set(a) | set(b)) if canon(a.get(k)) != canon(b.get(k))]
    off = {x.sort_id - y.sort_id for k in ("deck", "hand", "jokers", "discard_pile", "consumables") for x, y in zip(a[k], b[k])}
    return keys + (["sort_id order"] if len(off) > 1 else [])


def replay(seed: int, prefix: list, honest_menu: bool = True, **flags):
    """The panel game on `seed` after `prefix`, in an env built with evaluate.make_env(honest_menu=True,
    **flags) (scripted_shop.recipe_flags of the model that plays on; honest_menu=False for a scripted player). The prefix holds table indices of an env
    of the same recipe, or FactoredActions (Recorder.facts), looked up in this env's table (semantic
    replay: a run07 game replayed into run10's env reaches the same game state, tests/test_recipe_readouts.py)."""
    env = make_env(honest_menu=honest_menu, **flags)
    env.forced_steps = 0
    obs, _ = env.reset(seed=seed)
    for a in prefix:
        obs, *_ = env.step(a if isinstance(a, (int, np.integer)) else slot_of(env, a))
    return env, obs


def play_blind(env, obs, choose) -> tuple[bool, dict]:
    """Play the current blind with `choose(env, obs)` until it resolves; (cleared, stats)."""
    stats = Counter()
    while env._phase() == PLAYING_PHASE:  # noqa: SLF001
        a = int(choose(env, obs))
        fa = env.action_table[a] if a < len(env.action_table) else None
        if fa is not None:
            name = ActionType(fa.action_type).name
            if name == "PlayHand":
                gs = prepare_state(env.raw_state)
                hand = gs["hand"]
                offered = [tuple(t.card_target) for t in env.action_table if t.action_type == ActionType.PlayHand]
                _, best_s = best_play(gs, hand, offered)
                chosen = Scorer(gs, hand).total(tuple(fa.card_target))
                need = int(gs["blind"].chips) - int(gs.get("chips", 0))
                stats["hands"] += 1
                stats["best_played"] += int(chosen >= best_s)
                stats["clear_offered"] += int(best_s >= need)
                stats["clear_missed"] += int(best_s >= need and chosen < need)
            elif name == "Discard":
                stats["discards"] += 1
        obs, _, term, trunc, info = env.step(a)
        if term or trunc:
            break
    ph = env._phase()  # noqa: SLF001
    return ph not in (PLAYING_PHASE, GAME_OVER_PHASE), dict(stats)


def ceiling(raw: dict, seed: int) -> tuple[float, float, int, float]:
    """(mean best hand x hands / target, P(hands random hands reach target), hands, target) on random
    draws from the whole deck under the real blind."""
    gs = prepare_state(raw)
    blind = gs["blind"]
    target, hands = float(blind.chips), int(gs["round_resets"].get("hands", 4))
    hands = int(gs.get("current_round", {}).get("hands_left", hands) or hands)
    pool = list(gs.get("deck", [])) + list(gs.get("hand", [])) + list(gs.get("discard_pile", []))
    for c in pool:
        c.debuff = False
        if getattr(c, "facing", "front") == "back":
            c.facing = "front"
        blind.debuff_card(c)
    size = min(len(pool), int(gs.get("hand_size", 8)))
    rng = np.random.default_rng(seed)
    best = np.empty(N_CEILING)
    for k in range(N_CEILING):
        hand = [pool[i] for i in rng.permutation(len(pool))[:size]]
        gs["hand"] = hand
        best[k] = max(Scorer(gs, hand).total(c) for c in structural_combos(hand))
    sums = best[rng.integers(0, N_CEILING, size=(N_RESAMPLE, hands))].sum(axis=1)
    return float(best.mean() * hands / target), float(np.mean(sums >= target)), hands, target


def analyse_seed(agent: str, model, seed: int, ctrl: ss.ShopController, recorded: dict) -> dict:
    import torch
    flags = env_flags(agent)                                   # the agent's recipe's env (run10: discard menu, 640 slots)
    env = Recorder(make_env(**flags))
    scripted = agent in SCRIPTED
    if scripted:                                               # lookahead_shop_panel.ScriptedHandModel: reads this env's raw state
        model.bind(env)
        model.start(seed)
    _install_cut_counter()
    TABLE_CUTS[0] = 0
    row = ss.play_seed(env, model, ctrl, seed)
    cuts = TABLE_CUTS[0]
    rec = recorded.get(seed)
    ok = rec is not None and int(rec["blinds"]) == row["blinds"] and int(rec["steps"]) == row["steps"]
    blinds_seen = [b for _, b in env.starts]
    out = {"agent": agent, "seed": seed, "blinds": row["blinds"], "ante": row["ante"], "won": row["won"],
           "replay_matches": int(ok), "blinds_seen": "|".join(blinds_seen), "table_cuts": cuts, "sales_outside_shop": env.sales_outside_shop}
    if row["won"] or not env.starts:
        return out
    start, name = env.starts[-1]
    prefix = env.actions[:start]
    e, obs = replay(seed, prefix, **flags)
    raw = e.raw_state
    blind = raw.get("blind")
    jokers = list(raw.get("jokers") or [])
    keys = [ss.item(j)[0] for j in jokers]
    levels = raw.get("hand_levels")
    top = levels.most_played() if levels is not None else ""
    top = top[0] if isinstance(top, tuple) else top
    out.update(blind_name=name, boss=int(bool(getattr(blind, "boss", False))), death_ante=int(raw["round_resets"]["ante"]),
               dollars=int(raw.get("dollars", 0)), n_jokers=len(jokers), empty_slots=max(0, int(raw.get("joker_slots", 5)) - len(jokers)),
               xmult=sum(joker_type(k) == "xmult" for k in keys), jokers=" ".join(keys), top_hand=top or "",
               top_hand_level=levels[top].level if top else "")
    ratio, p, hands, target = ceiling(raw, seed)
    out.update(target=int(target), hands=hands, ceiling_ratio=round(ratio, 3), p_clear_random=round(p, 3))
    # the actual blind, replayed from the record (checks the prefix replay too)
    rest = iter(env.actions[start:])
    cleared, st = play_blind(e, obs, lambda _e, _o: next(rest))
    out.update(actual_cleared=int(cleared), scored=int(e.raw_state.get("chips", 0)), hands_played=st.get("hands", 0),
               best_played=st.get("best_played", 0), clear_offered=st.get("clear_offered", 0), clear_missed=st.get("clear_missed", 0),
               discards_used=st.get("discards", 0))
    out["frac_target"] = round(out["scored"] / max(1, target), 3)
    out["discards_left"] = int(e.raw_state.get("current_round", {}).get("discards_left", 0) or 0)
    # counterfactual players on the same deck order
    for kind in ("greedy", "lookahead"):
        e2, o2 = replay(seed, prefix, **flags)
        player = ScriptedPlayer(kind, seed=seed)
        player.env = run_wrapper_of(e2)                        # the RunWrapper (under the honest view, for a network's env)
        out[f"cf_{kind}"] = int(play_blind(e2, o2, lambda _e, _o: player.act())[0])
    if scripted:                                               # no network to sample: in reach by the deterministic players
        out["cf_sampled"] = ""
        out["label"] = "in_reach" if out["cf_greedy"] or out["cf_lookahead"] else ("out_weak_board" if p < 0.5 else "out_strong_board")
        return out
    wins = 0
    for t in range(N_SAMPLED):
        torch.manual_seed(seed * 100 + t)
        e3, o3 = replay(seed, prefix, **flags)
        wins += int(play_blind(e3, o3, lambda ee, oo: model.predict(oo, action_masks=ee.action_masks(), deterministic=False)[0])[0])
    out["cf_sampled"] = wins
    reach = out["cf_greedy"] or out["cf_lookahead"] or wins >= 2
    out["label"] = "in_reach" if reach else ("out_weak_board" if p < 0.5 else "out_strong_board")
    return out


def run_chunk(job: tuple) -> list[dict]:
    agent, model_path, seeds = job
    if agent in SCRIPTED:
        from lookahead_shop_panel import ScriptedHandModel
        model, recorded = ScriptedHandModel(agent), scripted_recorded(agent)
    else:
        from sb3_contrib import MaskablePPO
        model = MaskablePPO.load(str(ROOT / model_path), device="cpu")
        recorded = {int(r["seed"]): r for r in csv.DictReader(rf.open_text(RUNS / f"{agent}+shopC" / "runs.csv"))}
    ctrl = ss.ShopController("C")
    return [analyse_seed(agent, model, s, ctrl, recorded) for s in seeds]


def summary(rows: list[dict], sampled: str = "run07") -> list[str]:
    lines = []
    for agent in sorted({r["agent"] for r in rows}) + ["all"]:
        rs = [r for r in rows if agent in ("all", r["agent"])]
        deaths = [r for r in rs if "label" in r]
        n = len(deaths)
        lab = Counter(r["label"] for r in deaths)
        lines.append(f"{agent}: games {len(rs)}, replay matches {sum(r['replay_matches'] for r in rs)}, wins {sum(r['won'] for r in rs)}, deaths {n}")
        cut = [int(r["table_cuts"]) for r in rs if r.get("table_cuts") not in (None, "")]   # rows before 24 Oct have none
        if cut:
            lines.append(f"  tables cut past MAX_ACTIONS in the panel game: {sum(cut)} in {sum(c > 0 for c in cut)} of {len(cut)} games")
        if not n:
            continue
        lines.append("  labels: " + ", ".join(f"{k} {lab[k]} ({lab[k] / n:.0%})" for k in ("in_reach", "out_weak_board", "out_strong_board")))
        m = lambda k: np.mean([float(r[k]) for r in deaths])  # noqa: E731
        lines.append(f"  actual replay cleared (should be 0): {sum(r['actual_cleared'] for r in deaths)}; at a boss {m('boss'):.0%}; "
                     f"share of target scored {m('frac_target'):.2f}; >= 0.75 of target {np.mean([r['frac_target'] >= 0.75 for r in deaths]):.0%}")
        if all(r.get("cf_sampled") not in (None, "") for r in deaths):
            lines.append(f"  counterfactuals clear: greedy {m('cf_greedy'):.0%}, lookahead {m('cf_lookahead'):.0%}, {sampled} sampled any {np.mean([r['cf_sampled'] > 0 for r in deaths]):.0%}, "
                         f">= 2/8 {np.mean([r['cf_sampled'] >= 2 for r in deaths]):.0%}, mean {m('cf_sampled'):.2f}/8")
        else:                                                  # a scripted player: no sampled counterfactual
            lines.append(f"  counterfactuals clear: greedy {m('cf_greedy'):.0%}, lookahead {m('cf_lookahead'):.0%}, sampled n/a")
        held = [r for r in deaths if float(r["discards_left"]) > 0]
        lines.append(f"  deaths holding discards: {len(held) / n:.0%} ({len(held)}/{n}); lookahead clears "
                     + (f"{np.mean([float(r['cf_lookahead']) for r in held]):.0%} of those blinds" if held else "-"))
        lines.append(f"  board: ceiling ratio median {np.median([r['ceiling_ratio'] for r in deaths]):.2f}, P(clear random) mean {m('p_clear_random'):.2f}; "
                     f"jokers {m('n_jokers'):.2f}, empty slots {m('empty_slots'):.2f}, xMult {m('xmult'):.2f}, dollars {m('dollars'):.1f}")
        hp = sum(r["hands_played"] for r in deaths)
        lines.append(f"  fatal blind play: best combo played {sum(r['best_played'] for r in deaths) / max(1, hp):.0%} of {hp} hands; "
                     f"a clearing combo was offered but not played in {np.mean([r['clear_missed'] > 0 for r in deaths]):.0%} of deaths; "
                     f"discards used {m('discards_used'):.2f}, left unused {m('discards_left'):.2f}")
        by_ante = Counter((r["death_ante"], r["label"]) for r in deaths)
        lines.append("  by ante (in / weak / strong): " + "; ".join(
            f"A{a} {by_ante[(a, 'in_reach')]}/{by_ante[(a, 'out_weak_board')]}/{by_ante[(a, 'out_strong_board')]}" for a in sorted({r['death_ante'] for r in deaths})))
        seen = Counter(b for r in rs for b in r["blinds_seen"].split("|") if b)
        died = Counter(r["blind_name"] for r in deaths)
        rates = sorted(((died[b] / seen[b], b) for b in seen if seen[b] >= 20), reverse=True)
        lines.append("  death rate per encounter (>= 20 encounters): " + ", ".join(f"{b} {x:.0%} ({died[b]}/{seen[b]})" for x, b in rates[:12]))
    return lines


FACE_DOWN = ("The House", "The Fish", "The Mark", "The Wheel")


def sensitivity(rows: list[dict]) -> list[str]:
    """Checks on the in-reach label: without the face-down bosses (the scripted players see those
    cards, run07's honest view does not), deterministic players only, by board strength, by ante."""
    d = [r for r in rows if r.get("label")]
    f = lambda r, k: float(r[k])  # noqa: E731
    ir = lambda r: r["label"] == "in_reach"  # noqa: E731
    sh = lambda rs, fn: f"{np.mean([fn(r) for r in rs]):.0%} of {len(rs)}" if rs else "-"  # noqa: E731
    out = ["sensitivity (all models):",
           f"  in reach: all {sh(d, ir)}; without face-down bosses {sh([r for r in d if r['blind_name'] not in FACE_DOWN], ir)}; "
           f"at face-down bosses {sh([r for r in d if r['blind_name'] in FACE_DOWN], ir)}",
           f"  greedy or lookahead alone {sh(d, lambda r: f(r, 'cf_greedy') or f(r, 'cf_lookahead'))}; boss {sh([r for r in d if f(r, 'boss')], ir)}, "
           f"non-boss {sh([r for r in d if not f(r, 'boss')], ir)}",
           "  in reach by P(clear on random draws): " + "; ".join(
               f"[{lo}, {hi}) {sh([r for r in d if lo <= f(r, 'p_clear_random') < hi], ir)}" for lo, hi in ((0, 0.1), (0.1, 0.5), (0.5, 1.01))),
           f"  in-reach deaths scoring >= 75% of the target {sh([r for r in d if ir(r)], lambda r: f(r, 'frac_target') >= 0.75)}"]
    for a in sorted({int(f(r, "death_ante")) for r in d}):
        rs = [r for r in d if int(f(r, "death_ante")) == a]
        m = lambda k: np.mean([f(r, k) for r in rs])  # noqa: E731
        out.append(f"  A{a}: deaths {len(rs)}, in reach {np.mean([ir(r) for r in rs]):.0%}, weak board {np.mean([r['label'] == 'out_weak_board' for r in rs]):.0%}, "
                   f"P(clear random) {m('p_clear_random'):.2f}, xMult {m('xmult'):.2f}, empty slots {m('empty_slots'):.2f}, dollars {m('dollars'):.1f}")
    return out


BANDS = (("A1-3", 1, 3), ("A4", 4, 4), ("A5", 5, 5), ("A6+", 6, 99))
NAMED_BOSSES = ("The Serpent", "The Plant")


def bands(rows: list[dict]) -> list[str]:
    """run08 pre-registration readouts 2-4: per death-ante band, the in-reach share by the
    deterministic players alone (greedy or lookahead; the comparable figure, with a 95% binomial
    CI), the full label (reported, not compared: its sampled player is the analysed model), the
    weak-board share and the best-combo rate in the fatal blind; then the death rate per encounter
    at The Serpent and The Plant. run07 + C baseline: 80 / 61 / 50 / 52% deterministic, best combo
    43 / 35 / 38 / 37% (pooled 38%), Serpent 76%, Plant 54%."""
    f = lambda r, k: float(r[k])  # noqa: E731
    d = [r for r in rows if r.get("label")]
    out = ["pre-registered bands (deaths | deterministic in reach +/- 95% CI | full label in reach | weak board | best combo in the fatal blind):"]
    for name, lo, hi in BANDS + (("all", 1, 99),):
        rs = [r for r in d if lo <= int(f(r, "death_ante")) <= hi]
        if not rs:
            out.append(f"  {name}: no deaths")
            continue
        det = float(np.mean([bool(f(r, "cf_greedy") or f(r, "cf_lookahead")) for r in rs]))
        ci = 1.96 * math.sqrt(det * (1 - det) / len(rs))
        hands = sum(f(r, "hands_played") for r in rs)
        out.append(f"  {name}: {len(rs)} | {det:.0%} +/- {ci:.0%} | {np.mean([r['label'] == 'in_reach' for r in rs]):.0%} | "
                   f"{np.mean([r['label'] == 'out_weak_board' for r in rs]):.0%} | {sum(f(r, 'best_played') for r in rs) / max(1, hands):.0%} of {int(hands)} hands")
    seen = Counter(b for r in rows for b in str(r["blinds_seen"]).split("|") if b)
    died = Counter(r["blind_name"] for r in d)
    out.append("  death rate per encounter: " + ", ".join(f"{b} {died[b] / seen[b]:.0%} ({died[b]}/{seen[b]})" if seen[b] else f"{b} not met"
                                                         for b in NAMED_BOSSES))
    return out


def read_rows(paths) -> list[dict]:
    """Rows of failure-analysis CSVs with numbers parsed (as written by main)."""
    rows = [r for f in paths for r in csv.DictReader(open(f))]
    for r in rows:
        for k in ("replay_matches", "won", "boss", "death_ante", "actual_cleared", "frac_target", "cf_greedy", "cf_lookahead", "cf_sampled",
                  "ceiling_ratio", "p_clear_random", "n_jokers", "empty_slots", "xmult", "dollars", "hands_played", "best_played",
                  "clear_missed", "discards_used", "discards_left"):
            if r.get(k) not in (None, ""):
                r[k] = float(r[k]) if "." in r[k] else int(r[k])
        if not r.get("label"):
            r.pop("label", None)
    return rows


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--run", default="run07", help="model set (scripted_shop.model_set): run07, run08, run08@2M, ...; or a scripted player: lookahead, greedy")
    p.add_argument("--models", nargs="*", default=None)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--chunk", type=int, default=25)
    p.add_argument("--out", default=str(OUT))
    p.add_argument("--summarize", action="store_true", help="only re-read the CSVs in --out and print the summary")
    args = p.parse_args()
    out = Path(args.out)
    sampled = args.run.split("@")[0]
    sfile = out / ("summary.txt" if args.run == "run07" else f"summary_{args.run}.txt")
    models = [(args.run, "")] if args.run in SCRIPTED else [m for m in ss.model_set(args.run) if args.models is None or m[0] in args.models]
    if args.summarize:
        rows = read_rows(out / f"{a}+shopC.csv" for a, _ in models if (out / f"{a}+shopC.csv").exists())
        text = "\n".join(summary(rows, sampled) + sensitivity(rows) + bands(rows))
        print(text)
        sfile.write_text(text + "\n")
        return
    seeds = list(range(args.seed_offset, args.seed_offset + args.seeds))
    jobs = [(a, path, seeds[i:i + args.chunk]) for a, path in models for i in range(0, len(seeds), args.chunk)]
    rows: list[dict] = []
    if args.workers > 1:
        with ProcessPoolExecutor(args.workers) as ex:
            for res in ex.map(run_chunk, jobs):
                rows += res
    else:
        for j in jobs:
            rows += run_chunk(j)
    out.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows if "label" in r for k in r)) or list(rows[0])
    for agent in sorted({r["agent"] for r in rows}):
        with open(out / f"{agent}+shopC.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, restval="")
            w.writeheader()
            w.writerows(sorted((r for r in rows if r["agent"] == agent), key=lambda r: r["seed"]))
    text = "\n".join(summary(rows, sampled) + sensitivity(rows) + bands(rows))
    print(text)
    sfile.write_text(text + "\n")


if __name__ == "__main__":
    main()
