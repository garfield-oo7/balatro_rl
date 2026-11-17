"""A pool of helper processes that values shop C's sampled hands in parallel, on jackdaw 0.2.3 (the port of 42404f6's
`scripts/hand_pool.py`; Stage 3 step 4, O4).

As in 42404f6, hand k of a board has the NOPEEK seed seed_base + k, so each hand can be scored in any process and the
result is the same integer: the pool splits every board's hands into chunks, deals the chunks round-robin to the helpers
and reassembles them in hand order, so values (and every shop decision) are bit-identical to the serial loop
(tests/test_rs_hand_pool.py).

What changed: a Rust `Game` does not pickle, and 42404f6 pickled its scoring view and Card objects. The helpers receive
dicts: the Valuation's pool card dicts and draws once per Valuation (`token`), the decision's base snapshot dict and the
Small Blind's chips per batch, and per board its spec (joker dicts, `hands`, size, `probabilities_normal`, seed_base).
Each helper builds every pad-route board with `from_dict` itself (`rust_score.ShopBoard`).

Helpers are daemonic children of the process that creates the pool. A parent-pid watchdog ends a helper whose parent was
killed, and the parent raises instead of hanging if a helper dies.
"""
from __future__ import annotations

import multiprocessing as mp
import os
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

TIMEOUT = 120.0                                  # seconds a helper may take for one batch before the parent gives up


def hand_best(sb, spec: dict, draws, k: int, combos: dict, seed_control: bool = False) -> int:
    """Best structural-combo score of sampled hand k on the board `spec` (the body of Valuation._eval's serial loop),
    with hand k's NOPEEK seed set explicitly. `sb` is a rust_score.ShopBoard over the visit's pool."""
    import rust_shop_state as rs3
    from hand_combos import structural_combos
    size = spec["size"]
    idx = list(draws[k][:size])
    key = (k, size)
    if key not in combos:
        combos[key] = structural_combos([rs3.card(sb.cards[i]) for i in idx])
    seed = f"NOPEEK{spec['seed_base'] + (0 if seed_control else k)}"
    return sb.best(idx, combos[key], spec["jokers"], spec["hands"], size, spec["normal"], seed)


def _helper(conn, parent: int) -> None:
    import rust_score as rs
    visit = None                                 # (token, card dicts, draws, combos cache)
    while True:
        if os.getppid() != parent:               # the parent died without closing us
            return
        if not conn.poll(5.0):
            continue
        msg = conn.recv()
        if msg is None:
            return
        token, visit_blob, base_blob, jobs, seed_control = msg
        if visit_blob is not None:
            cards, draws = pickle.loads(visit_blob)
            visit = (token, cards, draws, {})
        _, cards, draws, combos = visit
        base, chips = pickle.loads(base_blob)
        sb = rs.ShopBoard(base, cards, chips)
        out = []
        for b, board_blob, k0, k1 in jobs:
            spec = pickle.loads(board_blob)
            out.append((b, k0, [hand_best(sb, spec, draws, k, combos, seed_control) for k in range(k0, k1)]))
        conn.send(out)


class HandPool:
    def __init__(self, n: int, ctx: str = "spawn") -> None:
        c = mp.get_context(ctx)
        self.n, self.conns, self.procs, self.has = n, [], [], []
        self.seed_control = False                # tests: every hand seeded with seed_base (a control that must fail)
        for _ in range(n):
            a, b = c.Pipe()
            p = c.Process(target=_helper, args=(b, os.getpid()), daemon=True)
            p.start()
            b.close()
            self.conns.append(a)
            self.procs.append(p)
            self.has.append(None)

    def eval_boards(self, token: int, visit_blob: bytes, base_blob: bytes, boards: list[bytes], n_hands: int) -> list[list[int]]:
        """boards: one pickled spec each; returns n_hands scores per board, in hand order."""
        per = max(1, -(-n_hands // self.n))
        units = [(b, k0, min(n_hands, k0 + per)) for b in range(len(boards)) for k0 in range(0, n_hands, per)]
        jobs: list[list] = [[] for _ in range(self.n)]
        for u, (b, k0, k1) in enumerate(units):
            jobs[u % self.n].append((b, boards[b], k0, k1))
        for w, conn in enumerate(self.conns):
            if jobs[w]:
                conn.send((token, None if self.has[w] == token else visit_blob, base_blob, jobs[w], self.seed_control))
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
