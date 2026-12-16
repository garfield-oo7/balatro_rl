"""Simulate masking rules for Joker moves before they are built.

Question (owner, 16 Dec 2026): which mask on joker moves keeps the agent from using up all its moves while still
letting it reach the best-scoring joker order?

One *decision* is the time before a hand is played. The agent may move one joker from slot p to slot s (take it out,
insert it at s). Each move costs 3 agent steps (Move, From, To). At most k+5 moves per decision for k jokers. After
every move the agent sees the scored menu, so the value of an order is the best score on the menu for that order.

Scores come from the jackdaw engine itself (Rust core, `jackdaw._core`): for every situation and every joker order,
every 1-5 card play of the dealt hand is scored and the maximum kept. No scoring model is involved.

Usage:
    RAYON_NUM_THREADS=1 .venvs/py-rust023/bin/python notes/decisions/v3/two_step_tarot/move_rule_sim/sim.py \
        [--n 3000] [--min-sensitive 1500] [--workers 2] [--cache FILE.json.gz]

`--cache` stores the engine score tables; a second run with the same file skips the engine. Outputs
`results.json` and `episodes.json` next to this file.
"""

from __future__ import annotations

import argparse
import glob
import gzip
import itertools
import json
import math
import os
import random
import sys
import time
from collections import Counter, deque

os.environ.setdefault("RAYON_NUM_THREADS", "1")

HERE = os.path.dirname(os.path.abspath(__file__))
A2_EVAL_GLOB = os.path.expanduser(
    "~/personal_projects/balatro_rl/jobs/v3a2/run/eval/v3_0_short_30M_dev/ckpt/*.jsonl"
)
KS = (3, 4, 5)
RULES = ("NONE", "A", "B", "D", "C")
RULE_NAMES = {
    "NONE": "any move",
    "A": "block straight back",
    "B": "tried orders blocked, start allowed",
    "D": "undo allowed, no redo",
    "C": "no revisits",
}
AGENTS = ("random", "guided", "guided_direct", "persistent")
POOLS = ("a2", "stress")
P_PLAY = 0.2  # random explorer: chance to play at each step
GUIDED_PATIENCE = 3  # guided explorer: tries in a row without improvement before it plays
STEPS_PER_MOVE = 3


def cap_for(k: int) -> int:
    return k + 5


# --------------------------------------------------------------------------------------------- engine score tables


def load_a2_sets(pattern: str) -> list[list[str]]:
    sets = []
    for f in sorted(glob.glob(pattern)):
        with open(f) as fh:
            for line in fh:
                d = json.loads(line)
                if "row" in d:
                    sets.append(d["row"]["jokers_at_end"].split())
    if not sets:
        kept = os.path.join(HERE, "results.json")
        if os.path.exists(kept):
            with open(kept) as fh:
                sets = [x.split() for x in json.load(fh)["setup"].get("a2_end_sets") or []]
        if not sets:
            raise SystemExit(f"no A2 rows found under {pattern} and no a2_end_sets in {kept}")
    return sets


def _reorder(game, perm, J):
    """Put the jokers in `perm` order (perm[i] = index in the added order) with adjacent swaps."""
    cur = list(range(len(perm)))
    for pos, want in enumerate(perm):
        i = cur.index(want)
        while i > pos:
            game.step(J(["SwapJokersLeft", i]))
            cur[i - 1], cur[i] = cur[i], cur[i - 1]
            i -= 1


def score_situation(args):
    """Engine: best menu score for every order of `jokers` (added in the given start order)."""
    sid, k, jokers, seed = args
    import jackdaw._core as core

    J = json.dumps
    g = core.Game.new("b_red", 1, seed)
    g.step(J(["SelectBlind"]))  # blind select first, so Dagger/Madness/Riff-raff do not fire
    for spec in jokers:
        key, _, edition = spec.partition("@")
        try:
            g.debug_add(key, edition=edition or None)
        except Exception as e:  # noqa: BLE001
            return {"sid": sid, "error": f"debug_add {key}: {e}"}
    got = [j["center"] for j in json.loads(g.view("jokers"))]
    if got != [spec.partition("@")[0] for spec in jokers]:
        return {"sid": sid, "error": f"jokers {got} != {jokers}"}
    hand = [c["front"] for c in json.loads(g.view("hand"))]
    n = len(hand)
    plays = [list(s) for r in range(1, 6) for s in itertools.combinations(range(n), r)]
    values = []
    best_play = []
    for perm in itertools.permutations(range(k)):
        base = g.clone()
        _reorder(base, perm, J)
        m, mp = -1, None
        for p in plays:
            h = base.clone()
            h.step(J(["PlayHand", p]))
            s = json.loads(h.view("last_score"))
            if s["total"] > m:
                m, mp = s["total"], (p, s["hand_type"])
        values.append(m)
        best_play.append(mp)
    return {
        "sid": sid,
        "k": k,
        "jokers": list(jokers),
        "seed": seed,
        "hand": hand,
        "values": values,
        "best_play": [[[hand[i] for i in p], ht] for p, ht in best_play],
    }


def draw_situations(sets, k, count, rng, offset, pool_name):
    """Joker sets from A2's end-of-game holdings: a random row with >= k jokers, a random k-subset, random order.

    pool "stress" then puts Blueprint in one random slot (unless the set has it), Brainstorm in another with
    probability 1/2, and gives one other joker the Polychrome edition (x1.5 Mult, applied in joker order)."""
    pool = [s for s in sets if len(s) >= k]
    out = []
    for i in range(count):
        s = rng.choice(pool)
        sub = rng.sample(s, k)  # random subset in random order = start order
        if pool_name == "stress":
            slots = list(range(k))
            rng.shuffle(slots)
            if "j_blueprint" not in sub:
                sub[slots[0]] = "j_blueprint"
            if rng.random() < 0.5 and "j_brainstorm" not in sub:
                sub[slots[1]] = "j_brainstorm"
            plain = [j for j in range(k) if sub[j] not in ("j_blueprint", "j_brainstorm")]
            if plain:
                j = rng.choice(plain)
                sub[j] = sub[j] + "@polychrome"
        tag = "S" if pool_name == "stress" else "X"
        out.append((f"{pool_name}_k{k}_{offset + i}", k, sub, f"MRS{k}{tag}{offset + i}"))
    return out


def build_tables(sets, n, min_sensitive, workers, rng, log, pool_name):
    from multiprocessing import Pool

    tables = {k: [] for k in KS}
    errors = []
    t0 = time.time()
    with Pool(workers) as pool:
        for k in KS:
            drawn = 0
            while True:
                sens = sum(1 for t in tables[k] if len(set(t["values"])) > 1)
                if len(tables[k]) >= n and sens >= min_sensitive:
                    break
                batch = max(200, n - len(tables[k])) if len(tables[k]) < n else 500
                jobs = draw_situations(sets, k, batch, rng, drawn, pool_name)
                drawn += batch
                for res in pool.imap(score_situation, jobs, chunksize=4):
                    if "error" in res:
                        errors.append(res)
                    else:
                        tables[k].append(res)
                log(f"{pool_name} k={k}: {len(tables[k])} situations, {sens} order-sensitive before batch, "
                    f"{time.time() - t0:.0f}s")
                if drawn > 40 * n:
                    log(f"k={k}: stopping draws at {drawn}")
                    break
    return tables, errors


def engine_checks():
    """Engine scores against hand-worked formulas for order pairs (the engine is the scorer; these show it scores
    order the way the joker texts say). Base chips c and mult m come from the same play with no jokers."""
    import jackdaw._core as core
    from jackdaw.core.builder import GameBuilder
    from jackdaw.engine import actions as A

    J = json.dumps
    out = []
    # 1. the earlier probe: Blueprint left of Joker 117 chips, Joker left of Blueprint 65
    for swap in (False, True):
        g = GameBuilder("b_red", 1, "PROBEJ02").joker("j_blueprint").joker("j_joker").build()
        if swap:
            g.step(A.SwapJokersRight(0))
        g.step(A.SelectBlind())
        c0 = g.chips
        g.step(A.PlayHand(card_indices=(0,)))
        out.append({"case": "probe_j2 Blueprint+Joker " + ("Joker first" if swap else "Blueprint first"),
                    "engine": g.chips - c0, "expected": 65 if swap else 117})

    def play(seed, jokers, cards):
        g = core.Game.new("b_red", 1, seed)
        g.step(J(["SelectBlind"]))
        for spec in jokers:
            key, _, ed = spec.partition("@")
            g.debug_add(key, edition=ed or None)
        g.step(J(["PlayHand", cards]))
        return json.loads(g.view("last_score"))

    cases = [
        # (jokers in order, formula(c, m, n_jokers))
        (["j_joker", "j_cavendish"], lambda c, m: c * (m + 4) * 3),
        (["j_cavendish", "j_joker"], lambda c, m: c * (m * 3 + 4)),
        (["j_blueprint", "j_joker"], lambda c, m: c * (m + 8)),
        (["j_joker", "j_blueprint"], lambda c, m: c * (m + 4)),
        (["j_cavendish", "j_brainstorm"], lambda c, m: c * m * 9),
        (["j_brainstorm", "j_cavendish"], lambda c, m: c * m * 3),
        (["j_joker@polychrome", "j_abstract"], lambda c, m: c * ((m + 4) * 1.5 + 6)),
        (["j_abstract", "j_joker@polychrome"], lambda c, m: c * ((m + 6 + 4) * 1.5)),
        (["j_joker", "j_jolly", "j_ramen"], lambda c, m: c * (m + 4) * 2),  # Jolly needs a pair: no effect
        (["j_ramen", "j_jolly", "j_joker"], lambda c, m: c * (m * 2 + 4)),
        (["j_blueprint", "j_cavendish", "j_joker"], lambda c, m: c * (m * 9 + 4)),
        (["j_joker", "j_blueprint", "j_cavendish"], lambda c, m: c * (m + 4) * 9),
        (["j_brainstorm", "j_joker", "j_cavendish"], lambda c, m: c * (m + 4) * 3),  # leftmost is itself: no copy
        (["j_cavendish", "j_joker", "j_brainstorm"], lambda c, m: c * ((m * 3 + 4) * 3)),
    ]
    seeds = ["CHK1", "CHK2", "CHK3"]
    for seed in seeds:
        base = play(seed, [], [0])  # one card: high card, no pair, so Jolly (+8 on a pair) does not fire
        c, m = base["chips"], base["mult"]
        for jokers, f in cases:
            s = play(seed, jokers, [0])
            exp = f(c, m)
            out.append({"case": f"{seed} {'+'.join(jokers)} on high card (c={c}, m={m})",
                        "engine": s["total"], "expected": exp})
    for r in out:
        r["expected"] = math.floor(r["expected"] + 1e-9)  # the engine floors the final score
        r["match"] = r["engine"] == r["expected"]
    return {"n": len(out), "matches": sum(r["match"] for r in out), "cases": out}


# --------------------------------------------------------------------------------------------- move graph


class MoveGraph:
    """Orders of k jokers as permutation tuples; a move (p, s) takes the joker at p out and inserts it at s."""

    def __init__(self, k: int):
        self.k = k
        self.perms = list(itertools.permutations(range(k)))
        self.index = {p: i for i, p in enumerate(self.perms)}
        self.pairs = [(p, s) for p in range(k) for s in range(k) if p != s]
        self.nb = []  # nb[o] = list of target order index per pair
        for perm in self.perms:
            row = []
            for p, s in self.pairs:
                lst = list(perm)
                x = lst.pop(p)
                lst.insert(s, x)
                row.append(self.index[tuple(lst)])
            self.nb.append(row)
        self.nbset = [sorted(set(r)) for r in self.nb]
        n = len(self.perms)
        self.dist = [self._bfs(src, frozenset()) for src in range(n)]

    def _bfs(self, src, blocked):
        d = [math.inf] * len(self.perms)
        d[src] = 0
        q = deque([src])
        while q:
            u = q.popleft()
            for v in self.nbset[u]:
                if d[v] == math.inf and v not in blocked:
                    d[v] = d[u] + 1
                    q.append(v)
        return d

    def dist_to_set(self, src, targets, blocked=frozenset()):
        """Fewest moves from src to any target, never entering a blocked order (src itself may be blocked)."""
        if src in targets:
            return 0
        seen = {src}
        q = deque([(src, 0)])
        while q:
            u, du = q.popleft()
            for v in self.nbset[u]:
                if v in seen or v in blocked:
                    continue
                if v in targets:
                    return du + 1
                seen.add(v)
                q.append((v, du + 1))
        return math.inf


def lis_len(seq):
    tails = []
    import bisect

    for x in seq:
        i = bisect.bisect_left(tails, x)
        if i == len(tails):
            tails.append(x)
        else:
            tails[i] = x
    return len(tails)


# --------------------------------------------------------------------------------------------- rules


class RuleState:
    """Within-decision history. `path` is the undo stack (rule D); `visited` every order seen; `prev` the order
    before the last move."""

    def __init__(self, rule, start):
        self.rule = rule
        self.start = start
        self.cur = start
        self.prev = None
        self.visited = {start}
        self.path = [start]
        self.history = [start]  # full sequence of orders, for checking that the summary gives the same mask

    def masked(self):
        """Orders a move may not produce now (as a function of the rule's summary)."""
        r = self.rule
        if r == "NONE":
            return set()
        if r == "A":
            return {self.prev} if self.prev is not None else set()
        if r == "B":
            return self.visited - {self.start}
        if r == "C":
            return set(self.visited)
        if r == "D":
            undo = self.path[-2] if len(self.path) >= 2 else None
            return self.visited - {undo}
        raise ValueError(r)

    def masked_from_history(self):
        """Same mask recomputed from the full order history only (independent check of the summary)."""
        h = self.history
        r = self.rule
        if r == "NONE":
            return set()
        if r == "A":
            return {h[-2]} if len(h) >= 2 else set()
        if r == "B":
            return set(h) - {h[0]}
        if r == "C":
            return set(h)
        # D: replay the undo stack from the history
        stack = [h[0]]
        for o in h[1:]:
            if len(stack) >= 2 and o == stack[-2]:
                stack.pop()
            else:
                stack.append(o)
        return set(h) - ({stack[-2]} if len(stack) >= 2 else set())

    def legal_pairs(self, g: MoveGraph):
        m = self.masked()
        return [i for i, t in enumerate(g.nb[self.cur]) if t not in m]

    def is_undo(self, target):
        return self.rule == "D" and len(self.path) >= 2 and target == self.path[-2]

    def apply(self, target):
        if self.is_undo(target):
            self.path.pop()
        else:
            self.path.append(target)
        self.prev = self.cur
        self.cur = target
        self.visited.add(target)
        self.history.append(target)

    def dist_to_best(self, g: MoveGraph, best):
        """Fewest further moves to a best order under this rule (math.inf if the mask cuts every route)."""
        if self.cur in best:
            return 0
        r = self.rule
        if r == "NONE":
            return min(g.dist[self.cur][b] for b in best)
        if r == "A":
            out = math.inf
            for v in g.nbset[self.cur]:
                if v != self.prev:
                    out = min(out, 1 + min(g.dist[v][b] for b in best))
            return out
        if r == "B":
            return g.dist_to_set(self.cur, best, frozenset(self.visited - {self.start}))
        if r == "C":
            return g.dist_to_set(self.cur, best, frozenset(self.visited))
        if r == "D":
            # undo j times along the path, then move forward through orders never visited
            blocked = frozenset(self.visited)
            out = math.inf
            for j in range(len(self.path)):
                a = self.path[-1 - j]
                if j >= out:
                    break
                out = min(out, j + g.dist_to_set(a, best, blocked))
            return out
        raise ValueError(r)


# --------------------------------------------------------------------------------------------- agents


def run_agent(agent, rule, g: MoveGraph, values, start, rng, record=False):
    k = g.k
    cap = cap_for(k)
    st = RuleState(rule, start)
    moves = 0
    stop = None
    steps_log = []
    best_seen = values[start]
    fails = 0
    returns = 0
    repeats = 0  # forward moves onto an order already seen in this decision (undo and return moves excluded)
    stuck_worse = False  # the last try lowered the score and the agent has not gone back
    check_ok = True

    def log(kind, pair=None):
        if record:
            steps_log.append(
                {
                    "kind": kind,
                    "pair": list(g.pairs[pair]) if pair is not None else None,  # (from slot, to slot)
                    "order": list(g.perms[st.cur]),
                    "score": values[st.cur],
                    "moves": moves,
                    "masked": sorted(list(g.perms[o]) for o in st.masked()),  # in force for the next move
                }
            )

    log("start")
    while True:
        if st.masked() != st.masked_from_history():
            check_ok = False
        if moves >= cap:
            stop = "cap"
            break
        legal = st.legal_pairs(g)
        if not legal:
            stop = "no_legal_move"
            break
        if agent == "random":
            if rng.random() < P_PLAY:
                stop = "chose_play"
                break
            pi = rng.choice(legal)
            kind = "undo" if st.is_undo(g.nb[st.cur][pi]) else "move"
            repeats += kind == "move" and g.nb[st.cur][pi] in st.visited
            st.apply(g.nb[st.cur][pi])
            moves += 1
            log(kind, pi)
        else:  # guided or persistent
            if fails >= (GUIDED_PATIENCE if agent in ("guided", "guided_direct") else math.inf):
                stop = "chose_play"
                break
            pi = rng.choice(legal)
            v_before = values[st.cur]
            came_from = st.cur
            kind = "undo" if st.is_undo(g.nb[st.cur][pi]) else "move"
            repeats += kind == "move" and g.nb[st.cur][pi] in st.visited
            st.apply(g.nb[st.cur][pi])
            moves += 1
            log(kind, pi)
            v_new = values[st.cur]
            stuck_worse = v_new < v_before
            if v_new > best_seen:
                best_seen = v_new
                fails = 0
            else:
                fails += 1
                if v_new < v_before and moves < cap and came_from not in st.masked():
                    back = [i for i, t in enumerate(g.nb[st.cur]) if t == came_from]
                    kind = "undo" if st.is_undo(came_from) else "return"
                    st.apply(came_from)
                    moves += 1
                    returns += 1
                    stuck_worse = False
                    log(kind, back[0])
                elif v_new < v_before and rule == "A" and agent != "guided_direct" and moves + 2 <= cap:
                    # A masks only the straight move back; a detour through a third order Z adjacent to both
                    # restores the better order in two moves. Z is the first such order (no score lookahead).
                    via = [i for i, z in enumerate(g.nb[st.cur]) if z != st.prev and came_from in g.nbset[z]]
                    if via:
                        st.apply(g.nb[st.cur][via[0]])
                        moves += 1
                        returns += 1
                        log("detour", via[0])
                        if values[st.cur] > best_seen:  # the detour itself found a better order: stay
                            best_seen = values[st.cur]
                            fails = 0
                            stuck_worse = False
                        else:
                            back = [i for i, t in enumerate(g.nb[st.cur]) if t == came_from]
                            st.apply(came_from)
                            moves += 1
                            stuck_worse = False
                            log("return", back[0])
    log("play")
    best_v = max(values)
    best = {i for i, v in enumerate(values) if v == best_v}
    d = st.dist_to_best(g, best)
    remaining = cap - moves
    out = {
        "final": values[st.cur],
        "on_best": st.cur in best,
        "share": values[st.cur] / best_v if best_v > 0 else 1.0,
        "worse_than_start": values[st.cur] < values[start],
        "moves": moves,
        "returns": returns,
        "repeats": repeats,
        "cap_after_worse_try": stop == "cap" and stuck_worse,
        "stop": stop,
        "unreach": d > remaining,
        "unreach_mask": d == math.inf,
        "unreach_cap": (d != math.inf) and d > remaining,
        "visited": len(st.visited),
        "path_len": len(st.path),
        "check_ok": check_ok,
        "path_summary": tuple(st.path),
        "mask_now": frozenset(st.masked()),
    }
    if record:
        out["log"] = steps_log
    return out


# --------------------------------------------------------------------------------------------- statistics


def wilson(x, n):
    if n == 0:
        return [None, None]
    z = 1.96
    p = x / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(c - h, 4), round(c + h, 4)]


def mean_ci(xs):
    n = len(xs)
    if n == 0:
        return None, [None, None]
    m = sum(xs) / n
    if n < 2:
        return m, [m, m]
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    h = 1.96 * sd / math.sqrt(n)
    return m, [m - h, m + h]


def prop(rows, key):
    x = sum(1 for r in rows if r[key])
    return {"p": round(x / len(rows), 4) if rows else None, "ci95": wilson(x, len(rows)), "x": x}


def meanstat(rows, key, nd=4):
    m, ci = mean_ci([float(r[key]) for r in rows])
    return {"mean": round(m, nd) if m is not None else None, "ci95": [round(c, nd) for c in ci] if m is not None else ci}


# --------------------------------------------------------------------------------------------- main


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=3000, help="situations per joker count (all)")
    ap.add_argument("--min-sensitive", type=int, default=1500,
                    help="keep drawing until this many situations per k have an order effect")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--seed", type=int, default=20261216)
    ap.add_argument("--cache", default=None, help="gzip JSON of engine tables (read if present, else written)")
    ap.add_argument("--a2-glob", default=A2_EVAL_GLOB)
    ap.add_argument("--n-stress", type=int, default=2000, help="situations per joker count, stress pool")
    ap.add_argument("--episodes-per-cell", type=int, default=6, help="example decisions per pool, k, rule, agent")
    args = ap.parse_args()

    def log(msg):
        print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

    rng = random.Random(args.seed)
    sets = load_a2_sets(args.a2_glob)
    t_start = time.time()
    if args.cache and os.path.exists(args.cache):
        with gzip.open(args.cache, "rt") as fh:
            cached = json.load(fh)
        tables = {pool: {int(k): v for k, v in t.items()} for pool, t in cached["tables"].items()}
        errors = cached["errors"]
        log(f"loaded tables from {args.cache}")
    else:
        tables, errors = {}, []
        for pool in POOLS:
            n = args.n if pool == "a2" else args.n_stress
            ms = args.min_sensitive if pool == "a2" else 0
            tables[pool], err = build_tables(sets, n, ms, args.workers, rng, log, pool)
            errors += err
        if args.cache:
            with gzip.open(args.cache, "wt") as fh:
                json.dump({"tables": tables, "errors": errors}, fh)
    t_engine = time.time() - t_start

    a2_freq = Counter(j for s_ in sets for j in s_)
    results = {
        "question": "masking rule for joker moves: avoid exhausting moves, still reach the best order",
        "engine": None,
        "setup": {
            "joker_source": "A2 (v3.0-short) 30M V3_DEV evaluation, jokers_at_end of 3,000 games: " + args.a2_glob,
            "a2_end_sets_by_size": dict(sorted(Counter(len(s_) for s_ in sets).items())),
            "a2_top_jokers": a2_freq.most_common(25),
            "a2_end_sets": [" ".join(s_) for s_ in sets],  # kept so a rerun works after the job copy is removed
            "pools": {
                "a2": "a random A2 game with >= k jokers at the end, a random k-subset, in random start order",
                "stress": "as a2, then Blueprint in one random slot, Brainstorm in another with prob 1/2, and one "
                "other joker Polychrome (x1.5 Mult in joker order): a stand-in for order-heavy late builds",
            },
            "game": "Red Deck White Stake, ante 1 Small Blind, a fresh seed per situation, jokers added after "
            "blind select, base hand levels, scaling jokers at their starting value, no editions in pool a2",
            "order_value": "max engine score over every 1-5 card play of the dealt hand (the scored menu's top)",
            "move": "take the joker at slot p out, insert at slot s; 3 agent steps; cap k+5 moves",
            "rules": RULE_NAMES,
            "agents": {
                "random": f"plays with prob {P_PLAY} each step, else a uniform legal (p, s) pair; plays when no "
                "move is legal or at the cap",
                "guided": f"uniform legal (p, s) try; if the score fell it goes back to the order it came from by the "
                "shortest legal route: one move under NONE, D (undo) and B (only when that order is the start); two "
                "moves under A (a detour through a third order, since only the straight move back is masked); no "
                f"route under C. It plays after {GUIDED_PATIENCE} tries in a row that do not "
                "beat the best score seen, at the cap, or when no move is legal; plays the order it stands on",
                "guided_direct": "the guided explorer, but it goes back only by a single legal move (the brief's "
                "literal reading): under A it cannot go back at all; identical to guided under NONE, B, D and C",
                "persistent": "the guided explorer without the 3-try stop: keeps trying until the cap or until no "
                "move is legal (a network that has not learned when to stop)",
                "planner": "fewest moves from the start to a best order (BFS on the move graph)",
            },
            "seed": args.seed,
            "n_target": args.n,
            "n_stress": args.n_stress,
            "min_sensitive": args.min_sensitive,
        },
        "engine_seconds": round(t_engine, 1),
        "errors": errors[:50],
        "n_errors": len(errors),
        "by_pool": {},
    }
    results["engine_checks"] = engine_checks()
    log(f"engine checks: {results['engine_checks']['matches']} of {results['engine_checks']['n']} match")
    try:
        from importlib.metadata import version

        results["engine"] = {"jackdaw": version("jackdaw"), "python": sys.executable}
    except Exception:  # noqa: BLE001
        results["engine"] = {"python": sys.executable}

    episodes = {"rules": RULE_NAMES, "agents": list(AGENTS), "pools": list(POOLS), "decisions": []}
    ctx = {"summary_checks": Counter(), "d_path_collisions": 0, "d_path_seen": {}, "episodes": episodes}
    for pool in POOLS:
        results["by_pool"][pool] = {}
        for k in KS:
            results["by_pool"][pool][str(k)] = analyse(pool, k, tables[pool][k], args, ctx)
            log(f"{pool} k={k}: agents done")

    results["mask_summary"] = {
        "check_summary_equals_full_history_mask_failures": dict(ctx["summary_checks"]),
        "D_mask_is_function_of_path_alone": ctx["d_path_collisions"] == 0,
        "D_path_collisions_with_different_masks": ctx["d_path_collisions"],
        "summaries": {
            "NONE": "nothing",
            "A": "the order before the last move (k slot indices)",
            "B": "the start order plus the set of visited orders (at most cap+1 orders)",
            "C": "the set of visited orders (at most cap+1 orders)",
            "D": "the undo path plus the set of visited orders (at most cap+1 orders in all; the path alone "
            "is not enough)",
        },
    }
    results["total_seconds"] = round(time.time() - t_start, 1)
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(results, fh, indent=1)
    with open(os.path.join(HERE, "episodes.json"), "w") as fh:
        json.dump(episodes, fh, separators=(",", ":"))
    log(f"wrote results.json and episodes.json ({len(episodes['decisions'])} decisions)")
    print_table(results)


def pick_episodes(rows, sens_idx, g, args):
    """Order-sensitive situations for episodes.json: first ones that show each rule's signature event (an undo
    under D, a detour under A, no legal move under B and C, a cap stop, a best order lost to the mask), then the
    first order-sensitive ones up to --episodes-per-cell."""
    want = {"D_undo", "A_detour", "B_no_legal", "C_no_legal", "cap", "mask_lost"}
    picked = []
    for i in sens_idx[:400]:
        if not want or len(picked) >= args.episodes_per_cell:
            break
        v = rows[i]["values"]
        hit = set()
        for rule in RULES:
            for agent in ("guided", "persistent"):
                arng = random.Random(f"{args.seed}|{rows[i]['sid']}|{agent}")
                res = run_agent(agent, rule, g, v, 0, arng, record=True)
                kinds = {s["kind"] for s in res["log"]}
                if rule == "D" and "undo" in kinds:
                    hit.add("D_undo")
                if rule == "A" and "detour" in kinds:
                    hit.add("A_detour")
                if rule in ("B", "C") and res["stop"] == "no_legal_move":
                    hit.add(f"{rule}_no_legal")
                if agent == "guided" and res["stop"] == "cap":
                    hit.add("cap")
                if res["unreach_mask"]:
                    hit.add("mask_lost")
        if hit & want:
            picked.append(i)
            want -= hit
    for i in sens_idx:
        if len(picked) >= args.episodes_per_cell:
            break
        if i not in picked:
            picked.append(i)
    return set(picked)


def analyse(pool, k, rows, args, ctx):
    g = MoveGraph(k)
    n_orders = len(g.perms)
    max_d = max(max(row) for row in g.dist)  # theory: fewest moves between two orders = k - LIS <= k-1
    lis_ok = all(g.dist[0][i] == k - lis_len(g.perms[i]) for i in range(n_orders))
    tie_hist = Counter()
    n_best_list, planner_moves, start_share = [], [], []
    for t in rows:
        v = t["values"]
        bv = max(v)
        nb = sum(1 for x in v if x == bv)
        n_best_list.append(nb)
        if nb == n_orders:
            tie_hist["all orders tie"] += 1
        elif nb == 1:
            tie_hist["one best order"] += 1
        elif nb <= 5:
            tie_hist["2-5 best orders"] += 1
        else:
            tie_hist["6+ best orders (not all)"] += 1
        best = {i for i, x in enumerate(v) if x == bv}
        planner_moves.append(min(g.dist[0][b] for b in best))
        start_share.append(v[0] / bv if bv > 0 else 1.0)
    sens_idx = [i for i, t in enumerate(rows) if len(set(t["values"])) > 1]
    kres = {
        "n": len(rows),
        "n_order_sensitive": len(sens_idx),
        "share_order_sensitive": prop([{"s": len(set(t["values"])) > 1} for t in rows], "s"),
        "orders": n_orders,
        "cap_moves": cap_for(k),
        "distinct_targets_per_move": (k - 1) ** 2,
        "move_pairs": k * (k - 1),
        "theory_max_moves_between_orders": max_d,
        "theory_matches_k_minus_lis": lis_ok,
        "ties": dict(tie_hist),
        "ties_order_sensitive": dict(
            Counter(
                "one best order" if n_best_list[i] == 1
                else ("2-5 best orders" if n_best_list[i] <= 5 else "6+ best orders (not all)")
                for i in sens_idx
            )
        ),
        "mean_best_orders_sensitive": round(sum(n_best_list[i] for i in sens_idx) / max(1, len(sens_idx)), 2),
        "planner": {},
        "no_moves_baseline": {},
        "cells": {},
    }
    for subset, idx in (("all", list(range(len(rows)))), ("order_sensitive", sens_idx)):
        pm = [planner_moves[i] for i in idx]
        kres["planner"][subset] = {
            "max_moves": max(pm) if pm else None,
            "mean_moves": meanstat([{"m": x} for x in pm], "m", 3),
            "hist": dict(sorted(Counter(pm).items())),
            "within_cap": all(x <= cap_for(k) for x in pm),
        }
        kres["no_moves_baseline"][subset] = {
            "on_best": prop([{"b": planner_moves[i] == 0} for i in idx], "b"),
            "share_of_best": meanstat([{"s": start_share[i]} for i in idx], "s"),
        }

    # planner under each rule from the start (constrained search) must equal the plain distance
    planner_rule_ok = True
    for i in sens_idx[:500]:
        v = rows[i]["values"]
        bv = max(v)
        best = {j for j, x in enumerate(v) if x == bv}
        for rule in RULES:
            if RuleState(rule, 0).dist_to_best(g, best) != planner_moves[i]:
                planner_rule_ok = False
    kres["planner_same_under_every_rule"] = planner_rule_ok

    per = {(rule, agent): [] for rule in RULES for agent in AGENTS}
    ep_pick = pick_episodes(rows, sens_idx, g, args)
    kres["episode_situations"] = [rows[i]["sid"] for i in sorted(ep_pick)]
    for i, t in enumerate(rows):
        v = t["values"]
        sens = len(set(v)) > 1
        for agent in AGENTS:
            for rule in RULES:
                arng = random.Random(f"{args.seed}|{t['sid']}|{agent}")  # same stream under every rule
                res = run_agent(agent, rule, g, v, 0, arng, record=i in ep_pick)
                res["sens"] = sens
                if not res["check_ok"]:
                    ctx["summary_checks"][rule] += 1
                if rule == "D":
                    key = (k, res["path_summary"])
                    prev = ctx["d_path_seen"].get(key)
                    if prev is not None and prev != res["mask_now"]:
                        ctx["d_path_collisions"] += 1
                    ctx["d_path_seen"].setdefault(key, res["mask_now"])
                if "log" in res:
                    bv = max(v)
                    bests = [list(g.perms[j]) for j, x in enumerate(v) if x == bv]
                    ctx["episodes"]["decisions"].append(
                        {
                            "sid": t["sid"],
                            "pool": pool,
                            "k": k,
                            "rule": rule,
                            "agent": agent,
                            "cap": cap_for(k),
                            "jokers_start_order": t["jokers"],
                            "hand": t["hand"],
                            "best_score": bv,
                            "start_score": v[0],
                            "best_play_at_start": t["best_play"][0],
                            "best_orders": bests[:24],
                            "n_best_orders": len(bests),
                            "planner_moves": planner_moves[i],
                            "steps": res["log"],
                            "final_score": res["final"],
                            "on_best": res["on_best"],
                            "moves_used": res["moves"],
                            "stop": res["stop"],
                            "best_unreachable_at_stop": res["unreach"],
                        }
                    )
                del res["path_summary"], res["mask_now"]
                res.pop("log", None)
                per[(rule, agent)].append(res)
    kres["paired_D_minus"] = {}
    for agent in ("guided", "guided_direct", "persistent", "random"):
        for other in ("NONE", "A", "B", "C"):
            dd = [r for r in zip(per[("D", agent)], per[(other, agent)]) if r[0]["sens"]]
            ds = mean_ci([a["share"] - b["share"] for a, b in dd])
            db = mean_ci([float(a["on_best"]) - float(b["on_best"]) for a, b in dd])
            dm = mean_ci([a["moves"] - b["moves"] for a, b in dd])
            kres["paired_D_minus"].setdefault(agent, {})[other] = {
                "n": len(dd),
                "score_share": {"mean": round(ds[0], 4), "ci95": [round(x, 4) for x in ds[1]]},
                "on_best": {"mean": round(db[0], 4), "ci95": [round(x, 4) for x in db[1]]},
                "moves": {"mean": round(dm[0], 3), "ci95": [round(x, 3) for x in dm[1]]},
            }
    for (rule, agent), rs in per.items():
        for subset in ("all", "order_sensitive"):
            sub = rs if subset == "all" else [r for r in rs if r["sens"]]
            if not sub:
                continue
            kres["cells"].setdefault(subset, {}).setdefault(rule, {})[agent] = {
                "n": len(sub),
                "on_best": prop(sub, "on_best"),
                "share_of_best": meanstat(sub, "share"),
                "worse_than_start": prop(sub, "worse_than_start"),
                "moves": meanstat(sub, "moves", 3),
                "agent_steps": round(STEPS_PER_MOVE * sum(r["moves"] for r in sub) / len(sub) + 1, 2),
                "returns_or_undos": meanstat(sub, "returns", 3),
                "repeat_moves": meanstat(sub, "repeats", 3),
                "distinct_orders_seen": meanstat(sub, "visited", 3),
                "hit_cap": prop([{"x": r["stop"] == "cap"} for r in sub], "x"),
                "no_legal_move": prop([{"x": r["stop"] == "no_legal_move"} for r in sub], "x"),
                "best_unreachable": prop(sub, "unreach"),
                "best_unreachable_by_mask": prop(sub, "unreach_mask"),
                "best_unreachable_by_cap": prop(sub, "unreach_cap"),
                "max_visited_orders": max(r["visited"] for r in sub),
                "cap_right_after_worse_try": prop([{"x": r["cap_after_worse_try"]} for r in sub], "x"),
            }
    return kres


def fmt_p(c):
    lo, hi = c["ci95"]
    return f"{100 * c['p']:.1f} ({100 * lo:.1f}-{100 * hi:.1f})"


def fmt_m(c, pct=False):
    lo, hi = c["ci95"]
    if pct:
        return f"{100 * c['mean']:.1f} ({100 * lo:.1f}-{100 * hi:.1f})"
    return f"{c['mean']:.2f} ({lo:.2f}-{hi:.2f})"


def print_table(results):
    for pool, by_k in results["by_pool"].items():
        for subset in ("order_sensitive", "all"):
            print(f"\n## pool {pool}, {subset}")
            print("| k | rule | agent | n | on best % | score % of best | worse than start % | moves | hit cap % | "
                  "no legal move % | best unreachable % (mask / cap) |")
            print("|---|---|---|---|---|---|---|---|---|---|---|")
            for k, kres in by_k.items():
                cells = kres["cells"].get(subset, {})
                for agent in AGENTS:
                    for rule in RULES:
                        c = cells.get(rule, {}).get(agent)
                        if not c:
                            continue
                        print(
                            f"| {k} | {rule} | {agent} | {c['n']} | {fmt_p(c['on_best'])} | "
                            f"{fmt_m(c['share_of_best'], True)} | {fmt_p(c['worse_than_start'])} | "
                            f"{fmt_m(c['moves'])} | {fmt_p(c['hit_cap'])} | {fmt_p(c['no_legal_move'])} | "
                            f"{fmt_p(c['best_unreachable'])} ({100 * c['best_unreachable_by_mask']['p']:.1f} / "
                            f"{100 * c['best_unreachable_by_cap']['p']:.1f}) |"
                        )


if __name__ == "__main__":
    main()
