"""Prototype exact speedups for scripted_shop.Valuation (stage 1 only):
  * structural_combos cached per (draw, hand size) within a visit (pure function of fixed card objects);
  * the 32 sampled hands valued in a pool of helper processes, hand k seeded NOPEEK{seed_base+k}
    exactly as the serial loop does (pure_score._freeze consumes one seed per Scorer);
  * optional exact prefetch: the boards _decide is about to request anyway are sent as one batch.
Values are bit-identical by construction; capture.same() checks it."""
import multiprocessing as mp
import os, pickle, sys, time
from pathlib import Path
ROOT = Path("/Users/garfield007/personal_projects/balatro_rl")
sys.path.insert(0, str(ROOT / "scripts"))
import numpy as np
import pure_score, scripted_shop as ss
from hand_features import HAND_TYPES, structural_combos

BIG = ("deck", "hand", "discard_pile", "shop_cards", "shop_boosters", "shop_vouchers", "pack_cards", "played_cards_area")


def _hand_best(gs, cards, draws, combos_cache, size, seed_base, k):
    """Exactly the body of Valuation._eval's loop for hand k, with its NOPEEK seed set explicitly."""
    hand = [cards[i] for i in draws[k][:size]]
    gs["hand"] = hand
    ck = (k, size)
    if ck not in combos_cache:
        combos_cache[ck] = structural_combos(hand)
    pure_score.set_rng_mode("independent", seed_base + k)
    scorer = pure_score.Scorer(gs, hand)
    return max(scorer.total(c) for c in combos_cache[ck])


def _worker(conn):
    visits = {}                                   # token -> (cards, draws, combos_cache)
    prev = pure_score.set_rng_mode("independent")
    while True:
        msg = conn.recv()
        if msg is None:
            return
        token, cards_blob, jobs = msg
        if cards_blob is not None:
            cards, draws = pickle.loads(cards_blob)
            visits = {token: (cards, draws, {})}
        cards, draws, cc = visits[token]
        out = []
        for board_id, board_blob, size, seed_base, k0, k1 in jobs:
            gs = pickle.loads(board_blob)
            out.append((board_id, k0, [_hand_best(gs, cards, draws, cc, size, seed_base, k) for k in range(k0, k1)]))
        conn.send(out)


class HandPool:
    def __init__(self, n: int, ctx: str = "forkserver"):
        c = mp.get_context(ctx)
        self.conns, self.procs, self.has = [], [], []
        for _ in range(n):
            a, b = c.Pipe()
            p = c.Process(target=_worker, args=(b,), daemon=True)
            p.start(); b.close()
            self.conns.append(a); self.procs.append(p); self.has.append(None)
        self.n = n

    def eval_boards(self, token, cards_blob, boards, n_hands):
        """boards: list of (board_blob, size, seed_base); returns one list of n_hands ints per board.
        Work units are (board, hand chunk); chunks are dealt round-robin over helpers."""
        per = max(1, -(-n_hands // self.n))                 # hands per unit: every board is split over all helpers
        units = [(b, k0, min(n_hands, k0 + per)) for b in range(len(boards)) for k0 in range(0, n_hands, per)]
        jobs = [[] for _ in range(self.n)]
        for u, (b, k0, k1) in enumerate(units):
            jobs[u % self.n].append((b, boards[b][0], boards[b][1], boards[b][2], k0, k1))
        for w, conn in enumerate(self.conns):
            if not jobs[w]:
                continue
            blob = None if self.has[w] == token else cards_blob
            self.has[w] = token
            conn.send((token, blob, jobs[w]))
        results = [[None] * n_hands for _ in boards]
        for w, conn in enumerate(self.conns):
            if not jobs[w]:
                continue
            for b, k0, vals in conn.recv():
                results[b][k0:k0 + len(vals)] = vals
        return results

    def close(self):
        for c in self.conns:
            c.send(None)
        for p in self.procs:
            p.join(timeout=5)


class FastValuation(ss.Valuation):
    pool: HandPool | None = None          # None: serial in-process, with the combos cache
    _tokens = iter(range(1, 1 << 60))

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._cc = {}
        self._token = next(FastValuation._tokens)
        self._cards_blob = None

    def _key(self, jokers, levels, hand_size, probs):
        levels = self.raw.get("hand_levels") if levels is None else levels
        hand_size = int(self.raw.get("hand_size", 8)) if hand_size is None else hand_size
        probs = dict(self.raw.get("probabilities") or {"normal": 1}) if probs is None else probs
        return (tuple(id(j) for j in jokers), tuple(levels.get(ht) for ht in HAND_TYPES), hand_size, tuple(sorted(probs.items()))), levels, hand_size, probs

    def _eval(self, jokers, levels=None, hand_size=None, probs=None):
        key, levels, hand_size, probs = self._key(jokers, levels, hand_size, probs)
        if key in self._boards:
            return self._boards[key]
        if self.stage != 1:
            return super()._eval(jokers, levels, hand_size, probs)
        self.prefetch([(jokers, levels, hand_size, probs)])
        return self._boards[key]

    def prefetch(self, specs):
        """Compute (and cache) every board in specs not yet cached, as one batch. Exact: each board's
        value is what _eval would compute; n_boards counts each computed board once."""
        todo, keys = [], []
        for jokers, levels, hand_size, probs in specs:
            key, levels, hand_size, probs = self._key(jokers, levels, hand_size, probs)
            if key in self._boards or key in keys:
                continue
            keys.append(key); todo.append((list(jokers), levels, hand_size, probs))
        if not todo:
            return
        t0 = time.perf_counter()
        n = len(self.draws)
        views = []
        for jokers, levels, hand_size, probs in todo:
            self._keep.append(jokers)
            size = max(1, min(hand_size, self.max_size))
            views.append((self._view(jokers, levels, size, probs), size))
        if self.pool is None:
            prev = pure_score.set_rng_mode("independent", self.seed_base)
            try:
                bests = [[_hand_best(gs, self.cards, self.draws, self._cc, size, self.seed_base, k) for k in range(n)] for gs, size in views]
            finally:
                pure_score.set_rng_mode(prev)
        else:
            if self._cards_blob is None:
                self._cards_blob = pickle.dumps((self.cards, self.draws), protocol=5)
            boards = [(pickle.dumps({k: v for k, v in gs.items() if k not in BIG}, protocol=5), size, self.seed_base) for gs, size in views]
            bests = self.pool.eval_boards(self._token, self._cards_blob, boards, n)
        for key, vals in zip(keys, bests):
            best = np.empty(n)
            best[:] = vals
            self._boards[key] = (best, np.zeros(n))
            self.n_boards += 1
        self.seconds += time.perf_counter() - t0


class PrefetchController(ss.ShopController):
    """scripted_shop._decide with two exact prefetch hooks: the offer boards before the offer loop,
    the remove and swap boards before the swap rule. Everything else is the original text."""

    def _decide(self, raw, phase, mask, table):
        from jackdaw.engine.economy import spendable_dollars
        legal = {}
        for i, fa in enumerate(table):
            if mask[i]:
                legal.setdefault((int(fa.action_type), fa.entity_target), i)
        def first(t):
            return next((i for (tt, _), i in legal.items() if tt == t), None)
        if self._pending is not None:
            kind, obj, rule = self._pending
            self._pending = None
            pool = raw.get("pack_cards" if kind == "pick" else "consumables" if kind == "use" else "shop_cards") or []
            idx = next((k for k, c in enumerate(pool) if c is obj), None)
            t = {"buy": ss.BUY, "pick": ss.PICK, "use": ss.USE}[kind]
            if idx is not None and (t, idx) in legal:
                if kind == "buy" and ss._set(obj) == "Planet":
                    self._pending = ("use", obj, "planet_use")
                return legal[(t, idx)], rule
        spend, res = spendable_dollars(raw), self.reserve_now()
        jokers = list(raw.get("jokers") or [])
        visit = self.visits[-1] if self.visits else None
        if phase == "pack_opening":
            return self._decide_pack(raw, legal, first, jokers)
        val = self._valuation(raw)
        # --- prefetch hook 1: every board add_parts(c) will request for the legal joker offers
        if isinstance(val, FastValuation) and val.stage == 1:
            specs = []
            for k, c in enumerate(raw.get("shop_cards") or []):
                if ss._set(c) == "Joker" and (ss.BUY, k) in legal:
                    size, probs = ss._passives({**raw, "hand_size": val._size_of(jokers)}, c, add=True)
                    specs += [(jokers + [c], None, size, probs), (jokers, None, val._size_of(jokers), None)]
            val.prefetch(specs)
        options = []
        mp_ = raw["hand_levels"].most_played()
        held_ht = str(getattr(mp_, "value", mp_))
        swap_offers = []
        for k, c in enumerate(raw.get("shop_cards") or []):
            cost = int(c.cost)
            if ss._set(c) == "Joker":
                if all(c is not x for x in self._seen):
                    self._seen.append(c)
                if (ss.BUY, k) in legal:
                    score_part, dollar_part = val.add_parts(c)
                    v = score_part + val.exchange * dollar_part
                    vpd = v / max(cost, 1)
                    if self.stage == 2 and id(c) not in self._offer_vpd:
                        self._offer_vpd[id(c)] = max(0.0, score_part) / max(cost, 1)
                    if visit is not None:
                        visit.best_vpd = vpd if ss.math.isnan(visit.best_vpd) else max(vpd, visit.best_vpd)
                        visit.best_value = v if ss.math.isnan(visit.best_value) else max(v, visit.best_value)
                    if vpd >= self.th.buy_bar:
                        if spend - cost >= res:
                            options.append((vpd, v, legal[(ss.BUY, k)], "buy", c))
                        elif cost <= spend and val.crosses(c):
                            options.append((vpd, v, legal[(ss.BUY, k)], "exception", c))
                elif len(jokers) >= int(raw.get("joker_slots", 5)) and not ss._is_negative(c):
                    swap_offers.append(c)
            elif ss._set(c) == "Planet" and (ss.BUY, k) in legal:
                ht = str(((c.ability or {}).get("consumeable") or {}).get("hand_type", ""))
                if ht == held_ht:
                    v = val.planet(ht)
                    vpd = v / max(cost, 1)
                    if vpd >= self.th.buy_bar and spend - cost >= res:
                        options.append((vpd, v, legal[(ss.BUY, k)], "planet", c))
        if options:
            vpd, v, idx, rule, card = max(options, key=lambda o: (o[0], o[1]))
            if self.stage == 2 and ss._set(card) == "Joker" and visit is not None:
                score_part, dollar_part = val.add_parts(card)
                visit.econ_buys += int(val.exchange * dollar_part > score_part)
            if ss._set(card) == "Planet":
                self._pending = ("use", card, "planet_use")
            return idx, rule
        if swap_offers:
            sellable = [i for i in range(len(jokers)) if (ss.SELL_JOKER, i) in legal]
            if sellable:
                # --- prefetch hook 2: the boards remove(i) and swap(weak, c) will request
                if isinstance(val, FastValuation) and val.stage == 1:
                    specs = [(jokers, None, None, None)]
                    for i in sellable:
                        rest = val.without(i)
                        specs.append((rest, None, val._size_of(rest), None))
                    val.prefetch(specs)
                    weak = min(sellable, key=lambda i: val.remove(i))
                    rest = val.without(weak)
                    specs = []
                    for c in swap_offers:
                        size, probs = ss._passives({**raw, "hand_size": val._size_of(rest)}, c, add=True)
                        specs.append((rest + [c], None, size, probs))
                    val.prefetch(specs)
                weak = min(sellable, key=lambda i: val.remove(i))
                w = val.remove(weak)
                sell_value = int(getattr(jokers[weak], "sell_cost", 0) or 0)
                best = None
                for c in swap_offers:
                    s = val.swap(weak, c)
                    delta = s - w
                    if visit is not None and (ss.math.isnan(visit.best_swap_delta) or delta > visit.best_swap_delta):
                        visit.best_swap_delta = delta
                    cost = int(c.cost)
                    ok_money = spend + sell_value - cost >= res or (cost <= spend + sell_value and val.crosses(c, val.without(weak)))
                    if delta >= self.th.swap_margin and ok_money and (best is None or delta > best[0]):
                        best = (delta, c, "swap_buy" if spend + sell_value - cost >= res else "exception")
                if best is not None:
                    self._pending = ("buy", best[1], best[2])
                    return legal[(ss.SELL_JOKER, weak)], "swap_sell"
        free = int(raw.get("joker_slots", 5)) - len(jokers)
        if free > 0:
            for k, b in enumerate(raw.get("shop_boosters") or []):
                key = str(getattr(b, "center_key", ""))
                if key.startswith("p_buffoon") and (ss.OPEN, k) in legal and spend - int(b.cost) >= res:
                    est = self._pack_estimate(val, key, jokers, free)
                    if est is not None:
                        visit.pack_estimates += 1
                        if est / max(int(b.cost), 1) < self.th.buy_bar:
                            visit.packs_declined += 1
                            continue
                    return legal[(ss.OPEN, k)], "pack"
        r = first(ss.REROLL)
        if r is not None and not self.rerolled():
            cr = raw.get("current_round", {})
            cost = 0 if cr.get("free_rerolls", 0) > 0 else int(cr.get("reroll_cost", 5))
            if spend - cost >= res:
                return r, "reroll"
        return first(ss.NEXT_ROUND), "leave"
