"""The joker-order check (`notes/decisions/upstream/jackdaw_130/adapter_design.md` section 3, unit 6.4): evaluation
only. Before each PlayHand the agent commits, `JokerOrderRecorder` scores that play under other joker orders on clones
of the live game (`NativeEnv.replay_play_orders`, `&self` in Rust) and writes one `joker_order` row per executed hand.
It never changes a game: the live step runs unchanged after the replay.

Orders, with n jokers held:
- n below 2: only the agent's order (`one`), for the self-check;
- 2 to `FULL_MAX`: every order (`full`), in Steinhaus-Johnson-Trotter order, one adjacent swap apart;
- above `FULL_MAX`, the shortcut: the sensitive jokers are permuted with the free jokers as one block (`block`),
  (s+1)! orders, plus the agent's own order when its free jokers are not side by side (`order_count`); with no free
  joker (a copier held, or every joker sensitive) that is every order (`full`); a hand that would need more than
  `MAX_ORDERS` orders, the agent's own counted, is `skipped` (counted, its agent's order still self-checked).

A joker is free when no Blueprint or Brainstorm is held, its key is on `FREE_KEYS` (jokers whose only effect on a
play's score is chips, or none; derived from jackdaw's `joker/` sources), it is not a chance joker, its edition is not
Holographic or Polychrome, and in the agent's-order scoring trace no event names it (as card or target) with mult,
x mult, money, a level, a swap or a retrigger. Premise: the score is chips times mult and a free joker only adds chips,
so only the relative order of the sensitive jokers matters. Orders with the same sensitive relative order must score
the same; a hand where they do not is counted as `premise_fail`. With no sensitive joker (s = 0) the block search
plays one order, so nothing tests the premise: the row's `premise_fail` is empty (None), not 0.

Row (stream `joker_order`, `COLUMNS`): `step` is the step count after the play, as the `hands` row's `step`, so the
readout joins a row to its blind through `hands`. "Beat" is `BlindRecorder`'s predicate on a clone's phase after the
play: it left `selecting_hand` for anything but `game_over`. Non-finite totals are written as `{"$f": ...}`.
The self-check: the agent's-order clone ends on the live post-step state hash, total and phase.

Readout (`check_complete`, then `readout`; checkpoint 2 review, `notes/decisions/advisor/upgrade130_cp2_*.md`): a
copy's headline is published only from complete data. With the check pinned on, its `hands` and `joker_order` rows
have unique (deal, step) keys and the same key set, each hand's blind has its `blinds` row, each deal has one
`game_end` and one mechanics row, and each deal's `hands` count equals its PlayHand count (the mechanics row's
`actions`, which T1 holds equal to the engine's `run/action_counts`). A hand whose search failed (`skipped`, an
order error, `premise_fail`) is `incomplete`: counted apart and left out of the headline and its neighbours, never
counted as a hand with no rescue. So the headline is a lower bound; `lost_blinds_with_incomplete` bounds the rest.
"""
from __future__ import annotations

import functools
import hashlib
import json
import math
from collections import Counter
from typing import Any

import gymnasium as gym

VERSION = 2                                             # 2: the cap counts the agent's order; s = 0 rows
FULL_MAX = 6
MAX_ORDERS = 40_320                                     # 8!
PLAY_HAND = 0
PLAYING, GAME_OVER = "selecting_hand", "game_over"
COPIERS = frozenset({"j_blueprint", "j_brainstorm"})
# rust_score.CHANCE_JOKERS (rust_score imports the jackdaw wheel at load, so the set is copied; a test keeps them equal)
CHANCE_JOKERS = frozenset({"j_misprint", "j_bloodstone", "j_space", "j_business", "j_reserved_parking", "j_8_ball"})
SENSITIVE_EDITIONS = frozenset({"holo", "polychrome"})
# Chips only in a play (jackdaw joker/batch_b, batch_c, batch_d, and mod.rs's shared t_chips rule) ...
CHIPS_KEYS = ("j_sly", "j_wily", "j_clever", "j_devious", "j_crafty", "j_banner", "j_scary_face", "j_odd_todd",
              "j_arrowhead", "j_blue_joker", "j_ice_cream", "j_square", "j_runner", "j_stone", "j_castle", "j_wee",
              "j_stuntman")
# ... or nothing in a play (mod.rs PASSIVE: hand evaluation, hand size, discards, shop prices). Money jokers (Golden,
# Cloud 9, Satellite, Delayed Gratification, Credit Card, To the Moon), Oops and every joker that changes cards
# (Midas Mask, Vampire, Hiker) stay off: an unlisted key is sensitive, which costs only search time.
NO_SCORE_KEYS = ("j_juggler", "j_drunkard", "j_merry_andy", "j_troubadour", "j_four_fingers", "j_shortcut",
                 "j_smeared", "j_pareidolia", "j_splash", "j_ring_master", "j_chaos", "j_astronomer")
FREE_KEYS = frozenset(CHIPS_KEYS + NO_SCORE_KEYS)
SENSITIVE_EVENT_FIELDS = ("mult", "x_mult", "dollars", "level")
COLUMNS = ("seed", "step", "ante", "slot", "n_jokers", "keys", "method", "orders", "n_sensitive", "errors",
           "agent_total", "best_total", "points_lost", "agent_best", "agent_beat", "best_beat", "rescue", "best_order",
           "selfcheck", "premise_fail")


def config() -> dict:
    """The check's identity: version, FULL_MAX, the order cap and the free-key allowlist's sha256."""
    allow = json.dumps(sorted(FREE_KEYS) + ["|"] + sorted(COPIERS | CHANCE_JOKERS | SENSITIVE_EDITIONS))
    return {"version": VERSION, "full_max": FULL_MAX, "max_orders": MAX_ORDERS,
            "allowlist_sha256": hashlib.sha256(allow.encode()).hexdigest()}


# ------------------------------------------------------------------------------------------------------- orders
@functools.cache
def sjt_orders(n: int) -> tuple[tuple[int, ...], ...]:
    """Every permutation of range(n) in Steinhaus-Johnson-Trotter order (Even's speedup): identity first, each next
    one an adjacent swap of the last."""
    perm, dirs = list(range(n)), [-1] * n                 # dirs[v]: where value v moves
    out = [tuple(perm)]
    while True:
        mobile, at = -1, -1
        for i, v in enumerate(perm):
            j = i + dirs[v]
            if 0 <= j < n and perm[j] < v and v > mobile:
                mobile, at = v, i
        if mobile < 0:
            return tuple(out)
        j = at + dirs[mobile]
        perm[at], perm[j] = perm[j], perm[at]
        for v in range(mobile + 1, n):
            dirs[v] = -dirs[v]
        out.append(tuple(perm))


def block_units(free: list[bool]) -> list[list[int]]:
    """The shortcut's units: each sensitive joker alone, then the free jokers as one block in their agent's order."""
    block = [i for i in range(len(free)) if free[i]]
    return [[i] for i in range(len(free)) if not free[i]] + ([block] if block else [])


def order_count(free: list[bool]) -> int:
    """How many orders `block_orders` plays: (units)!, plus the agent's own order when it is not one of them (its free
    jokers are not side by side)."""
    block = [i for i in range(len(free)) if free[i]]
    apart = bool(block) and block != list(range(block[0], block[0] + len(block)))
    return math.factorial(len(block_units(free))) + int(apart)


def block_orders(free: list[bool]) -> list[list[int]]:
    """The shortcut's orders: the agent's order first, then every order of the units (each sensitive joker, and the
    free jokers as one block in their agent's order), units in SJT order."""
    units = block_units(free)
    ident = list(range(len(free)))
    out = [ident]
    for perm in sjt_orders(len(units)):
        order = [j for u in perm for j in units[u]]
        if order != ident:
            out.append(order)
    return out


def free_flags(jokers: list[dict], play: dict | None) -> list[bool]:
    """Rules 1-5 (module docstring) per joker of a snapshot's `areas.jokers`, with `play` the agent's-order scoring
    trace (None: unknown, every joker sensitive)."""
    keys = [str(j.get("center") or "") for j in jokers]
    if play is None or COPIERS & set(keys):
        return [False] * len(jokers)
    named: set[int] = set()
    for e in play.get("events") or []:
        if (e.get("kind") == "retrigger" or e.get("swap") or any(f in e for f in SENSITIVE_EVENT_FIELDS)):
            named.update(int(e[k]) for k in ("card", "target") if e.get(k) is not None)
    return [k in FREE_KEYS and k not in CHANCE_JOKERS and _edition(j) not in SENSITIVE_EDITIONS
            and int(j.get("sort_id", -1)) not in named for k, j in zip(keys, jokers)]


def _edition(j: dict) -> str:
    e = j.get("edition")
    return str(e.get("type", "")) if isinstance(e, dict) else str(e or "")


# ------------------------------------------------------------------------------------------------------- search
def search(native, a: int, jokers: list[dict], full_max: int = FULL_MAX) -> dict:
    """Score table entry `a` (a PlayHand) of the live `native` env under the orders `module docstring` names. Returns
    the method, the orders, the per-order outcomes `(total, phase, error)`, the agent's-order post-play hash, and the
    free flags (None when the method needed no trace)."""
    n = len(jokers)
    ident = list(range(n))
    if n < 2 or n <= full_max:
        orders = [ident] if n < 2 else [list(o) for o in sjt_orders(n)]
        out, h, _ = native.replay_play_orders(a, orders)
        return {"method": "one" if n < 2 else "full", "orders": orders, "out": out, "hash": h, "free": None}
    (first,), h, play = native.replay_play_orders(a, [ident], True)
    free = free_flags(jokers, json.loads(play) if play else None)
    if order_count(free) > MAX_ORDERS:                  # the agent's own order counted (checkpoint 2 review)
        return {"method": "skipped", "orders": [ident], "out": [first], "hash": h, "free": free}
    orders = block_orders(free) if any(free) else [list(o) for o in sjt_orders(n)]
    out, h, _ = native.replay_play_orders(a, orders)
    return {"method": "block" if any(free) else "full", "orders": orders, "out": out, "hash": h, "free": free}


def beats(phase: str | None) -> bool:
    return phase is not None and phase not in (PLAYING, GAME_OVER)


def _rank(x: float | None) -> float:
    return -math.inf if x is None or x != x else x


def same_total(a, b) -> bool:
    """Equal totals, nan equal to nan (snapshot `{"$f": ...}` numbers decoded)."""
    a, b = dec(a), dec(b)
    if isinstance(a, float) and isinstance(b, float) and a != a and b != b:
        return True
    return a == b


def premise_failed(orders: list[list[int]], out: list[tuple], free: list[bool]) -> bool:
    """Whether two orders with the same relative order of the sensitive jokers scored differently (total or beat)."""
    seen: dict[tuple[int, ...], tuple] = {}
    for order, (total, phase, err) in zip(orders, out):
        key = tuple(j for j in order if not free[j])
        got = (total, beats(phase), err is None)
        if key in seen:
            t0, b0, ok0 = seen[key]
            if not (same_total(t0, total) and b0 == got[1] and ok0 == got[2]):
                return True
        else:
            seen[key] = got
    return False


def outcome_fields(res: dict, keys: list[str]) -> dict:
    """The row's search fields from `search`'s result (agent's order = order 0)."""
    out, orders, method = res["out"], res["orders"], res["method"]
    agent_total, agent_phase, agent_err = out[0]
    f: dict[str, Any] = {"method": method, "orders": len(orders),
                         "n_sensitive": None if res["free"] is None else res["free"].count(False),
                         "errors": sum(o[2] is not None for o in out), "agent_total": enc(agent_total),
                         "agent_beat": int(beats(agent_phase)), "premise_fail": 0}
    ok = [i for i, o in enumerate(out) if o[2] is None]
    if method == "skipped" or not ok:
        return {**f, "best_total": None, "points_lost": None, "agent_best": None, "best_beat": None, "rescue": None,
                "best_order": None}
    best = max(ok, key=lambda i: _rank(out[i][0]))
    best_total = out[best][0]
    best_beat = any(beats(out[i][1]) for i in ok)
    agent_best = agent_err is None and (_rank(agent_total) >= _rank(best_total) or same_total(agent_total, best_total))
    lost = None if agent_total is None else best_total - agent_total
    if method == "block":                               # s = 0: one order, the premise untested (None)
        f["premise_fail"] = int(premise_failed(orders, out, res["free"])) if False in res["free"] else None
    return {**f, "best_total": enc(best_total), "points_lost": enc(0.0 if agent_best else lost),
            "agent_best": int(agent_best), "best_beat": int(best_beat),
            "rescue": int(best_beat and not beats(agent_phase)), "best_order": [keys[j] for j in orders[best]]}


def enc(x):
    """A float as the row writes it: non-finite as `{"$f": "inf" | "-inf" | "nan"}`."""
    if isinstance(x, float) and not math.isfinite(x):
        return {"$f": "nan" if x != x else ("inf" if x > 0 else "-inf")}
    return x


def dec(x):
    return float(x["$f"]) if isinstance(x, dict) and set(x) == {"$f"} else x


# ----------------------------------------------------------------------------------------------------- recorder
class JokerOrderRecorder(gym.Wrapper):
    """Sits under `BlindRecorder` on the native face (`native_eval.RunFace`). `rows`: this game's `joker_order` rows,
    cleared at every reset. `seconds`: time spent in the replays since construction (not written to any row)."""

    def __init__(self, env: gym.Env, full_max: int = FULL_MAX) -> None:
        super().__init__(env)
        self.full_max = full_max
        self.seconds = 0.0
        self.seed = None
        self.rows: list[dict] = []
        self._steps = 0

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, **kw):
        out = self.env.reset(**kw)
        self.seed = kw.get("seed")
        self.rows, self._steps = [], 0
        return out

    def step(self, action):
        import time

        import rust_shop_state as rs3
        from native_eval import RunFace, run_of
        rw = run_of(self.env)
        if not isinstance(rw, RunFace):
            raise TypeError("the joker-order check runs on the native face only (adapter_design.md section 3)")
        a = int(action)
        table = rw.action_table
        pending = None
        if a < len(table) and table[a].action_type == PLAY_HAND:
            d = rs3.snapshot_of(rw.cache).d
            jokers = d["areas"]["jokers"]
            t0 = time.perf_counter()
            res = search(rw.native, a, jokers, self.full_max)
            self.seconds += time.perf_counter() - t0
            keys = [str(j.get("center") or "") for j in jokers]
            pending = ({"seed": self.seed, "ante": int(d["round_resets"]["ante"]),
                        "slot": d["game"].get("blind_on_deck") or "", "n_jokers": len(jokers), "keys": keys},
                       res, keys)
        obs, reward, term, trunc, info = self.env.step(action)
        self._steps += 1
        if pending is not None and "run/dead_end" not in info:
            head, res, keys = pending
            live = rs3.snapshot_of(rw.cache).d["sim"]["last_score"] or {}
            total, phase, err = res["out"][0]
            check = (err is None and res["hash"] == rw.native.state_hash() and phase == rw.native.phase
                     and same_total(total, live.get("total")))
            row = {**head, "step": self._steps, **outcome_fields(res, keys), "selfcheck": int(check)}
            self.rows.append({k: row[k] for k in COLUMNS})
        return obs, reward, term, trunc, info


# ------------------------------------------------------------------------------------------------------ readout
def incomplete(r: dict) -> bool:
    """A hand whose search failed: `skipped`, an order that raised, or `premise_fail` (module docstring, Readout)."""
    return r["method"] == "skipped" or bool(int(r.get("errors") or 0)) or bool(r.get("premise_fail"))


def _keys(name: str, stream: str, rows: list[dict]) -> set:
    keys = [(r["seed"], r["step"]) for r in rows]
    if dup := sorted(k for k, c in Counter(keys).items() if c > 1):
        raise SystemExit(f"{name}: {stream} rows repeat (deal, step) {dup[:5]}; the joker-order readout is withheld")
    return set(keys)


def check_complete(name: str, deals: set, rows: list[dict], hands: list[dict], blinds: list[dict],
                   game_end: list[dict], mech: list[dict]) -> None:
    """One copy's streams on its deals, before its joker-order readout is published (module docstring, Readout);
    SystemExit naming the first gap."""
    def refuse(what: str):
        raise SystemExit(f"{name}: {what}; the joker-order readout is withheld (incomplete data)")
    hand_keys, row_keys = _keys(name, "hands", hands), _keys(name, "joker_order", rows)
    if gone := sorted(hand_keys - row_keys):
        refuse(f"hands at (deal, step) {gone[:5]} have no joker_order row")
    if extra := sorted(row_keys - hand_keys):
        refuse(f"joker_order rows at (deal, step) {extra[:5]} have no hands row")
    blind_keys = Counter((b["seed"], b["blind_no"]) for b in blinds)
    if dup := sorted(k for k, c in blind_keys.items() if c > 1):
        refuse(f"blinds rows repeat (deal, blind) {dup[:5]}")
    if gone := sorted({(h["seed"], h["blind_no"]) for h in hands} - set(blind_keys)):
        refuse(f"hands in (deal, blind) {gone[:5]} have no blinds row")
    for stream, got in (("game_end", game_end), ("mechanics", mech)):
        per = Counter(g["seed"] for g in got)
        if bad := sorted(d for d in deals if per.get(d, 0) != 1):
            refuse(f"deals {bad[:5]} have {[per.get(d, 0) for d in bad[:5]]} {stream} rows, not one")
    played = Counter(h["seed"] for h in hands)
    plays = {m["seed"]: int((m.get("actions") or {}).get("PlayHand", 0)) for m in mech}
    if bad := sorted(d for d in deals if played.get(d, 0) != plays[d]):
        refuse(f"deals {bad[:5]} have {[played.get(d, 0) for d in bad[:5]]} hands rows against "
               f"{[plays[d] for d in bad[:5]]} PlayHand actions")


def readout(groups: list[tuple[str, list[dict], list[dict], list[dict]]]) -> dict:
    """The check's readout over (copy, joker_order rows, hands rows, blinds rows) groups (one copy, or every copy
    pooled; rows join within a copy only; each copy passed `check_complete` first). Headline (owner, 17 Dec): blinds
    the agent lost after a hand where a best order would have beaten the blind and the agent's order did not, counted
    on complete hands only. Beside it: every such hand (`rescues`), the share of searched complete hands (`full` or
    `block`) played on a best order, and the points lost on them (finite values; the non-finite ones counted apart);
    then the incomplete hands by reason and the lost blinds holding one (`lost_blinds_with_incomplete`, where the
    headline cannot say), and the block hands whose premise was untestable (s = 0)."""
    lost_blinds, open_blinds, rows_all = 0, 0, []
    for name, rows, hands, blinds in groups:
        blind_of = {(h["seed"], h["step"]): h["blind_no"] for h in hands}
        outcome = {(b["seed"], b["blind_no"]): b.get("outcome") for b in blinds}
        lost, unsure = set(), set()
        for r in rows:
            if (r["seed"], r["step"]) not in blind_of:
                raise SystemExit(f"{name}: joker_order row deal {r['seed']} step {r['step']} has no hands row")
            b = (r["seed"], blind_of[(r["seed"], r["step"])])
            if outcome.get(b) != "lost":
                continue
            if incomplete(r):
                unsure.add(b)
            elif r.get("rescue"):
                lost.add(b)
        lost_blinds += len(lost)
        open_blinds += len(unsure - lost)
        rows_all += rows
    done = [r for r in rows_all if not incomplete(r)]
    searched = [r for r in done if r["method"] in ("full", "block")]
    pl = [dec(r["points_lost"]) for r in searched if r.get("points_lost") is not None]
    finite = [float(x) for x in pl if math.isfinite(float(x))]
    return {"hands": len(rows_all), "searched": len(searched), "blinds_lost_after_rescue": lost_blinds,
            "rescues": sum(int(r.get("rescue") or 0) for r in done),
            "on_best_order_share": (sum(int(r["agent_best"] or 0) for r in searched) / len(searched)
                                    if searched else None),
            "points_lost_mean": sum(finite) / len(finite) if finite else None, "points_lost_total": sum(finite),
            "points_lost_non_finite": len(pl) - len(finite),
            "methods": dict(sorted(Counter(r["method"] for r in rows_all).items())),
            "incomplete": len(rows_all) - len(done), "lost_blinds_with_incomplete": open_blinds,
            "skipped": sum(r["method"] == "skipped" for r in rows_all),
            "premise_fail": sum(int(r.get("premise_fail") or 0) for r in rows_all),
            "premise_untested": sum(r["method"] == "block" and r.get("premise_fail") is None for r in rows_all),
            "selfcheck_mismatch": sum(not r.get("selfcheck") for r in rows_all),
            "order_errors": sum(int(r.get("errors") or 0) for r in rows_all)}


def headline(name: str, jo: dict) -> str:
    """The printed readout line of one copy (or pooled)."""
    share = "n/a" if jo["on_best_order_share"] is None else f"{jo['on_best_order_share']:.1%}"
    mean = "n/a" if jo["points_lost_mean"] is None else f"{jo['points_lost_mean']:.4g}"
    return (f"joker order {name}: {jo['blinds_lost_after_rescue']} blinds lost after a hand a best order would have "
            f"won; {jo['rescues']} such hands; {share} of {jo['searched']} searched hands on a best order; points "
            f"lost mean {mean}, total {jo['points_lost_total']:.4g} ({jo['points_lost_non_finite']} non-finite); "
            f"{jo['incomplete']} incomplete hands, left out (skipped {jo['skipped']}, premise_fail "
            f"{jo['premise_fail']}, orders that raised {jo['order_errors']}); {jo['lost_blinds_with_incomplete']} more "
            f"lost blinds hold an incomplete hand; premise untested {jo['premise_untested']}; self-check mismatches "
            f"{jo['selfcheck_mismatch']}")
