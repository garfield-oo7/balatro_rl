"""A pool of helper processes that values the scripted shop's sampled hands in parallel.

Valuation (scripted_shop.py) scores N sampled hands per board. Hand k's NOPEEK random seed is
seed_base + k purely by call order (pure_score._freeze consumes one seed per Scorer), so each hand
can be scored in any process with set_rng_mode("independent", seed_base + k) and the result is the
same integer. The pool splits every board's hands into chunks, deals the chunks round-robin to the
helpers and reassembles them in hand order: values, and so every shop decision, are bit-identical
to the serial loop (tests/test_scripted_shop.py checks boards, whole games and pool sizes).

Helpers are daemonic children of the process that creates the pool. A parent-pid watchdog ends a
helper whose parent was killed, and the parent raises instead of hanging if a helper dies.

Used by the training wrapper (scripts/shop_in_loop.py, --shop-pool N); evaluation runs serial.
"""
from __future__ import annotations

import multiprocessing as mp
import os
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# card lists a board's scoring view does not need (the helper gets the visit's cards once)
BIG = ("deck", "hand", "discard_pile", "shop_cards", "shop_boosters", "shop_vouchers", "pack_cards", "played_cards_area")
TIMEOUT = 120.0                                  # seconds a helper may take for one batch before the parent gives up


def hand_best(gs: dict, cards: list, draws, combos: dict, size: int, seed_base: int, k: int) -> int:
    """Best structural-combo score of sampled hand k on the board `gs`: the body of Valuation's
    serial loop, with hand k's NOPEEK seed set explicitly."""
    import pure_score
    from hand_features import structural_combos
    hand = [cards[i] for i in draws[k][:size]]
    gs["hand"] = hand
    key = (k, size)
    if key not in combos:
        combos[key] = structural_combos(hand)
    pure_score.set_rng_mode("independent", seed_base + k)
    scorer = pure_score.Scorer(gs, hand)
    return max(scorer.total(c) for c in combos[key])


def _helper(conn, parent: int) -> None:
    import pure_score
    pure_score.set_rng_mode("independent")
    visit = None                                 # (token, cards, draws, combos cache)
    while True:
        if os.getppid() != parent:               # the parent died without closing us
            return
        if not conn.poll(5.0):
            continue
        msg = conn.recv()
        if msg is None:
            return
        token, cards_blob, jobs = msg
        if cards_blob is not None:
            cards, draws = pickle.loads(cards_blob)
            visit = (token, cards, draws, {})
        _, cards, draws, combos = visit
        out = []
        for b, board_blob, size, seed_base, k0, k1 in jobs:
            gs = pickle.loads(board_blob)
            out.append((b, k0, [hand_best(gs, cards, draws, combos, size, seed_base, k) for k in range(k0, k1)]))
        conn.send(out)


class HandPool:
    def __init__(self, n: int, ctx: str = "spawn") -> None:
        c = mp.get_context(ctx)
        self.n, self.conns, self.procs, self.has = n, [], [], []
        for _ in range(n):
            a, b = c.Pipe()
            p = c.Process(target=_helper, args=(b, os.getpid()), daemon=True)
            p.start()
            b.close()
            self.conns.append(a)
            self.procs.append(p)
            self.has.append(None)

    def eval_boards(self, token: int, cards_blob: bytes, boards: list[tuple[bytes, int, int]], n_hands: int) -> list[list[int]]:
        """boards: (scoring-view blob, hand size, seed_base) each; returns n_hands scores per board, in hand order."""
        per = max(1, -(-n_hands // self.n))
        units = [(b, k0, min(n_hands, k0 + per)) for b in range(len(boards)) for k0 in range(0, n_hands, per)]
        jobs: list[list] = [[] for _ in range(self.n)]
        for u, (b, k0, k1) in enumerate(units):
            jobs[u % self.n].append((b, boards[b][0], boards[b][1], boards[b][2], k0, k1))
        for w, conn in enumerate(self.conns):
            if jobs[w]:
                conn.send((token, None if self.has[w] == token else cards_blob, jobs[w]))
                self.has[w] = token
        results: list[list] = [[None] * n_hands for _ in boards]
        for w, conn in enumerate(self.conns):
            if not jobs[w]:
                continue
            if not conn.poll(TIMEOUT):
                raise RuntimeError(f"hand pool helper {w} (pid {self.procs[w].pid}, alive {self.procs[w].is_alive()}) gave no answer in {TIMEOUT:.0f} s")
            for b, k0, vals in conn.recv():
                results[b][k0:k0 + len(vals)] = vals
        return results

    def close(self) -> None:
        for c in self.conns:
            try:
                c.send(None)
            except (BrokenPipeError, OSError):
                pass
        for p in self.procs:
            p.join(timeout=5)
            if p.is_alive():
                p.terminate()
