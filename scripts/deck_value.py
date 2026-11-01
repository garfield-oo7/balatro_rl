"""Deck-change valuation for shop C3 v1 (shop01 stage 1, notes/decisions/shop01_plan.md, campaign log amendment 1).

C's one-hand test applied to the deck instead of the joker board: deal hands from the card pool (deck + hand + discard,
never the deck order), score each hand's best structural combo with the held jokers before and after the change, value
= mean gain per hand / next boss target (the units of `scripted_shop.Valuation`'s joker values).

A deck change touches only some pool cards (the "affected" set: the targets of an enhancement, suit, rank, seal or
Death, the cards The Hanged Man destroys), and a hand without any of them scores the same before and after (paired
draws; a destroyed card's slot is filled by the next card of the permutation, so only hands that drew it change). So

    value = P(an affected card is among the first `size` of a random permutation)
            x mean paired gain over N_HANDS permutations drawn conditional on that (exact rejection sampling),

which has the expectation of C's plain estimate with far less variance (stage 0 found the plain estimate dominated by
the few hands that drew the card). Tarot effects are jackdaw's own handlers (`consumables.use_consumable`) run on
copied cards and applied with jackdaw's `_apply_consumable_result` to a scratch state over the copied pool; effects
that create cards, pay money, level hands or touch jokers are not deck changes and are worth 0 here (score only, as
C's stage 1: Blue Seal, Gold, Lucky's $20 and round-end effects are not counted).

Arcana pack estimate (before opening; C3 never looks inside an unopened pack): every Tarot in jackdaw's pool is valued
on targets chosen from a hand dealt at random from the pool, and the pack's expected pick is the mean best of `extra`
uniform draws from those values (as C estimates Buffoon packs). Targets: up to N_CANDIDATES sets of the Tarot's
maximum size (highest-nominal, lowest-nominal, random), the best kept.
"""
from __future__ import annotations

import math
from typing import Any, Callable

import numpy as np

import pure_score
import scripted_shop as ss
from hand_features import structural_combos

N_CANDIDATES = 4
PACK_DRAWS = 2000
MAX_TRIES = 10_000


def _copy(obj):
    return ss._copy(obj)  # noqa: SLF001


def tarot_keys() -> list[str]:
    from jackdaw.engine.data.prototypes import TAROTS
    return sorted(TAROTS)


class keep_card_ids:
    """Restore jackdaw's process-wide card id counter on exit: creating a Card on the side (a Tarot to value) must not
    move the live game's next sort_id (score_guard checks it; stage 0 found the same leak in pack generation)."""

    def __enter__(self):
        from jackdaw.engine import card as card_module
        self._m, self._n = card_module, card_module._sort_id_counter  # noqa: SLF001
        return self

    def __exit__(self, *exc):
        self._m._sort_id_counter = self._n  # noqa: SLF001
        return False


def make_tarot(key: str):
    from jackdaw.engine.card import Card
    with keep_card_ids():
        c = Card()
        c.set_ability(key)
    return c


def target_size(tarot) -> tuple[int, bool]:
    from jackdaw.env.action_space import get_consumable_target_info
    lo, hi, needs = get_consumable_target_info(tarot)
    return (max(hi, lo, 1) if needs else 0), bool(needs)


def apply_tarot(tarot, pool: list, target_idx: list[int], raw: dict[str, Any]) -> tuple[list, list[int]] | None:
    """(pool after, destroyed pool indices) of using `tarot` on pool cards `target_idx`; the pool is a list of copies
    and is modified in place. None if the Tarot is not a deck change."""
    from jackdaw.engine import consumables as cons
    from jackdaw.engine.game import _apply_consumable_result
    t = _copy(tarot)
    targets = [pool[i] for i in target_idx]
    scratch = {"deck": list(pool), "hand": [], "jokers": [], "consumables": [], "dollars": 0, "consumable_usage": {}}
    ctx = cons.ConsumableContext(card=t, highlighted=targets, hand_cards=targets, jokers=[], consumables=[],
                                 playing_cards=scratch["deck"], rng=_copy(raw.get("rng")), game_state=scratch)
    try:
        with keep_card_ids():
            res = cons.use_consumable(t, ctx)
    except Exception:  # noqa: BLE001 (a handler needing more state than the scratch: not valued)
        return None
    if res is None or res.create or res.add_to_deck or res.level_up or res.add_edition or res.dollars \
            or res.destroy_jokers or res.money_set is not None or res.hand_size_mod:
        return None
    if not (res.enhance or res.change_suit or res.change_rank or res.copy_card or res.destroy or res.add_seal):
        return None
    with keep_card_ids():
        _apply_consumable_result(scratch, res, t)
    alive = {id(c) for c in scratch["deck"]}
    return pool, [i for i, c in enumerate(pool) if id(c) not in alive]


class DeckValuation:
    """Deck-change values on one board. `base` is C's Valuation for the visit (its card pool copy, hand size, view,
    target, independent-rng seed); the conditional draws come from their own rng seeded from `seed`."""

    def __init__(self, base: ss.Valuation, raw: dict[str, Any], seed: int) -> None:
        self.base, self.raw, self.seed = base, raw, seed
        self.jokers = list(raw.get("jokers") or [])
        self.n = len(base.cards)
        self.size = max(1, min(base._size_of(self.jokers) if hasattr(base, "_size_of") else int(raw.get("hand_size", 8)), base.max_size))  # noqa: SLF001
        self._before: dict[tuple, np.ndarray] = {}
        self._draws: dict[tuple, list] = {}
        self.boards = 0

    def p_hit(self, affected: tuple[int, ...]) -> float:
        """P(at least one affected card among the first `size` of a uniform permutation of the pool)."""
        n, k, s = self.n, len(affected), self.size
        if k == 0 or s <= 0:
            return 0.0
        if n - k < s:
            return 1.0
        return 1.0 - math.comb(n - k, s) / math.comb(n, s)

    def draws(self, affected: tuple[int, ...]) -> list[np.ndarray]:
        """N_HANDS full permutations whose first `size` entries contain an affected index (rejection sampling)."""
        if affected not in self._draws:
            rng = np.random.default_rng([self.seed, *affected])
            aff, out = set(affected), []
            for _ in range(len(self.base.draws)):
                for _try in range(MAX_TRIES):
                    perm = rng.permutation(self.n)
                    if aff.intersection(perm[:self.size].tolist()):
                        break
                out.append(perm)
            self._draws[affected] = out
        return self._draws[affected]

    def _score(self, cards: list, perms: list[np.ndarray], removed: set[int]) -> np.ndarray:
        """Best structural-combo score per permutation (C's stage-1 hand scoring, independent rng)."""
        base = self.base
        gs = base._view(self.jokers, self.raw.get("hand_levels"), self.size, dict(self.raw.get("probabilities") or {"normal": 1}))  # noqa: SLF001
        prev = pure_score.set_rng_mode("independent", base.seed_base)
        try:
            best = np.empty(len(perms))
            for k, perm in enumerate(perms):
                idx = [i for i in perm if i not in removed][:self.size] if removed else perm[:self.size]
                hand = [cards[i] for i in idx]
                gs["hand"] = hand
                scorer = pure_score.Scorer(gs, hand)
                best[k] = max(scorer.total(c) for c in structural_combos(hand))
        finally:
            pure_score.set_rng_mode(prev)
        self.boards += 1
        return best

    def value(self, change: Callable[[list], tuple[list, list[int]] | None], affected: tuple[int, ...]) -> float | None:
        """Value of a pool change touching `affected` (pool indices); None if the change does not apply."""
        affected = tuple(sorted(set(affected)))
        if not affected:
            return None
        out = change([_copy(c) for c in self.base.cards])
        if out is None:
            return None
        after_pool, destroyed = out
        perms = self.draws(affected)
        if affected not in self._before:
            self._before[affected] = self._score(self.base.cards, perms, set())
        after = self._score(after_pool, perms, set(destroyed))
        gain = float(np.mean(after - self._before[affected]))
        return self.p_hit(affected) * gain / max(1.0, self.base.target)

    def tarot(self, tarot, hand_idx: list[int], rng: np.random.Generator, candidates: list[list[int]] | None = None) -> tuple[float, list[int]] | None:
        """(best value, its target pool indices) of `tarot` over target candidates from `hand_idx`; None if not a deck change."""
        k, needs = target_size(tarot)
        if not needs:
            return None
        cands = candidates if candidates is not None else self.candidates(hand_idx, k, rng)
        best = None
        for tgt in cands:
            v = self.value(lambda pool, t=tgt: apply_tarot(tarot, pool, t, self.raw), tuple(tgt))
            if v is not None and (best is None or v > best[0]):
                best = (v, list(tgt))
        return best

    def candidates(self, hand_idx: list[int], k: int, rng: np.random.Generator) -> list[list[int]]:
        k = min(k, len(hand_idx))
        if k <= 0:
            return []
        nominal = lambda i: getattr(getattr(self.base.cards[i], "base", None), "nominal", 0) or 0  # noqa: E731
        by = sorted(hand_idx, key=lambda i: (nominal(i), i))
        out = [sorted(by[-k:]), sorted(by[:k])]
        for _ in range(N_CANDIDATES - 2):
            out.append(sorted(rng.choice(hand_idx, size=k, replace=False).tolist()))
        uniq = []
        for c in out:
            if c not in uniq:
                uniq.append(c)
        return uniq

    def arcana_estimate(self, booster_key: str, free_choices: int | None = None) -> float:
        """Expected value of an unopened Arcana pack's pick(s): every Tarot in the pool valued on a hand dealt at random
        from the pool (no peeking at the deck order), expected best `choose` of `extra` uniform draws."""
        from jackdaw.engine.data.prototypes import BOOSTERS
        rng = np.random.default_rng([self.seed, 7])
        hand_idx = sorted(rng.choice(self.n, size=min(self.n, int(self.raw.get("hand_size", 8))), replace=False).tolist())
        values, cands = [], {}
        for key in tarot_keys():
            t = make_tarot(key)
            k, needs = target_size(t)
            if needs and k not in cands:                     # one candidate list per target size: shared draws and baselines
                cands[k] = self.candidates(hand_idx, k, rng)
            r = self.tarot(t, hand_idx, rng, cands.get(k)) if needs else None
            values.append(max(0.0, r[0]) if r is not None else 0.0)
        cfg = BOOSTERS[booster_key].config
        extra, choose = int(cfg.get("extra", 3)), int(cfg.get("choose", 1))
        if free_choices is not None:
            choose = min(choose, free_choices)
        draws = np.sort(rng.choice(np.array(values), size=(PACK_DRAWS, extra)), axis=1)[:, ::-1]
        return float(draws[:, :choose].sum(axis=1).mean())
