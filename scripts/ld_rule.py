"""Round 31 LD, the last-hand dig (notes/decisions/rust_port/round31_plan.md v3 section 2, FROZEN 23 Nov 2026, and
amendment A1). Imported only for arms with `ld`.

**Trigger (plan section 1).** `LDHand` is an `lhf_rule.LHFHand`. `choose` calls `super().choose` exactly once, so `k`
advances once, and returns its index `out` unchanged unless all of these hold: `out` is a PlayHand with no step-aside
(`last_reason == ""`; `last_f` absent or `path == "plain"`), `hands_left == 1`, the search ran and every option is
valued 0, the mask offers a discard that holds Bell's forced card (`offered_disc`, never `discards_left`), no Mr. Bones
is on the board (debuffed or not), the blind is not The Hook, no excluded board class applies, and the bound U is a
finite number below `need`.

**The bound U (2.1-2.5).** On a static deterministic board (`rust_score.is_static_deterministic`) U is LH's own
`best_score`, the preview total of the control's play `c = table[out].card_target`. Otherwise U is the total of `c` on
the high board (`Scorer._high_pair` and `Scorer._play`, dict route, inside LD's own independent context); `bounds()` is
never called. The Hook gets no bound.

**The action (2.6-2.11).** C1: `hand \\ K` for each keep set K of `keep_sets_v2(hand, c)` (under a forced card f, a K
holding f loses f when the discard then has at most 5 cards), kept when the target is offered. Else C2: `hand \\ c`
(with f added under a forced card, at most 5 cards), when offered. Else the first offered discard with the most cards
in table order, unranked. C1 and C2 are ranked by D draws each from the public pool: the sorted multiset of public keys
of the draw pile (`lhf_rule.project`), rebuilt as stand-ins with synthetic ids (`lhf_rule.canonical_snapshot`). Each
draw samples `min(len(discard), len(pool))` pool positions without replacement (`Generator.choice(..., replace=False)`,
sampled order kept); the new hand is the kept cards in slot order plus the draws; its value is `min(1, best / need)`
over `structural_combos_v2`, 0 for an empty hand. Highest mean wins; ties go to fewer cards, then the smaller slot
tuple. Seeds: `default_rng([909540, k])` and `rng_context("independent", seed_base(909540, k))`, opened after LH's
context closed.

**Logging (2.12).** The `lh_log` row is the control's: `note` passes the saved baseline index. Each candidate state
also writes an `ld_log` row with the control row's decision fields (`BASE_FIELDS`) and the baseline and executed
table indices: `row` = "ld" when LD's trigger holds (the action in `exec_*`), "declined" with every failing guard in
`reasons` otherwise. The play loop's `before_live` then stamps the executed entry's type and targets (`live_*`). The
hidden-path all-zero play gets an audit-only declined row. U is computed for every plain candidate outside The Hook,
declined or not. The shadow mode (`mode="shadow"`) runs the same code and
always returns `out`.
"""
from __future__ import annotations

import hashlib
import math
import os
import time
from pathlib import Path
from typing import Any

import numpy as np

import lhf_rule
import lookahead_hand_rule as lhr
import public_view as pv

VERSION = 1
LD_SEED = lhr.LH_SEED + 31                 # 909540; seed_base spans are disjoint from LH v2's and LHF hidden's
D = 16                                     # draws per ranked candidate (F5 may lower it to 8 by amendment)
MAX_CANDIDATES = 17
MAX_DISCARD = 5
PLAY, DISCARD = lhr.PLAY, lhr.DISCARD
HOOK = "bl_hook"
MR_BONES = "j_mr_bones"
EXCLUDED_JOKERS: frozenset[str] = frozenset()   # F3(a-b) board classes excluded by amendment (none at the build)
MODES = (True, "shadow")
SAMPLER = "numpy Generator.choice(len(pool), size=min(len(discard), len(pool)), replace=False), order kept"
COUNTERS = ("candidates", "triggers", "acted", "declined", "evals")
BASE_FIELDS = ("net_type", "net_targets", "lh_type", "lh_targets", "changed", "seeds", "best_value", "n_face_down")
CAPTURE_ENV = "LD_CAPTURE_DIR"             # shadow runs only: each would-act state saved for F5's timings


def module_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def config(mode: bool | str = True, draws: int = D) -> dict[str, Any]:
    """The `ld` identity block."""
    if mode not in MODES:
        raise ValueError(f"LD mode {mode!r}, expected one of {MODES}")
    return {"version": VERSION, "mode": "shadow" if mode == "shadow" else "act", "seed": LD_SEED, "draws": int(draws),
            "max_candidates": MAX_CANDIDATES, "sampler": SAMPLER, "pool": "lhf_rule.project public keys, stand-ins",
            "plays": "public_view.structural_combos_v2", "bound": "static: LH best_score; else Scorer high board",
            "excluded_jokers": sorted(EXCLUDED_JOKERS), "module_sha256": module_sha256()}


def offered_discards(table: list, mask, forced: int | None) -> dict[tuple, int]:
    """Mask-legal discards holding Bell's forced card, target -> table index, in table order."""
    return lhf_rule.offered(table, mask, forced)[1]


def candidates(n: int, keep_sets: list, c: tuple, disc: dict, forced: int | None) -> tuple[list[tuple], str]:
    """(discard targets, level) by plan 2.6: C1 from the keep sets, else C2, else the first offered discard with the
    most cards ("first_largest", one unranked target). Targets are sorted slot tuples, in lexicographic order."""
    c1: set[tuple] = set()
    for keep in keep_sets:
        k = set(keep)
        if forced is not None and forced in k and n - (len(k) - 1) <= MAX_DISCARD:
            k.discard(forced)
        t = tuple(i for i in range(n) if i not in k)
        if t in disc:
            c1.add(t)
    if c1:
        if len(c1) > MAX_CANDIDATES:
            raise AssertionError(f"LD: {len(c1)} C1 candidates (at most {MAX_CANDIDATES})")
        return sorted(c1), "C1"
    t = tuple(i for i in range(n) if i not in set(c))
    if forced is not None and forced not in t:
        t = tuple(sorted(set(t) | {forced}))
    if len(t) <= MAX_DISCARD and t in disc:
        return [t], "C2"
    if not disc:
        return [], ""
    first = max(disc, key=len)                  # max keeps the first of the largest, in table order
    return [first], "first_largest"


def public_board(game, d: dict[str, Any], forced: int | None) -> tuple[dict, Any, list, list]:
    """(the canonical public snapshot, its live holder, the hand, the pool): the visible hand in slot order and the draw
    pile rebuilt from its public keys as stand-ins with synthetic ids (lhf_rule's projection; plan 2.7)."""
    from rust_shop_state import card
    v, _ = lhf_rule.canonical_snapshot(lhf_rule.project(d, [], True, True, forced))
    return v, lhr.ViewLive(game, v), [card(x) for x in v["areas"]["hand"]], [card(x) for x in v["areas"]["deck"]]


class LDLeak(AssertionError):
    """LD's information-leak assert (plan section 4, stop 9)."""


def leak_check(d: dict[str, Any], v: dict[str, Any], hand: list, pool: list) -> None:
    """The live projection assertion on what LD's scorer and ranker are fed (code review r1 item 3; LHF's H2 hook is
    restored before LD builds its board): the hand is the visible hand in slot order; the draw pile and the known
    discards are stand-ins with ids at or above the live id counter; the pile is in public-key order and its keys are
    the live pile's keys; the ranker's pool is that pile, card for card. Raises LDLeak."""
    a, nid = d["areas"], int(d["sim"]["next_sort_id"])
    deck = v["areas"]["deck"]
    keys = [pv.public_key(c) for c in deck]
    why = ""
    if [int(c["sort_id"]) for c in v["areas"]["hand"]] != [int(c["sort_id"]) for c in a["hand"]] or \
            [int(c.sort_id) for c in hand] != [int(c["sort_id"]) for c in v["areas"]["hand"]]:
        why = "the scored hand is not the visible hand in slot order"
    elif any(int(c["sort_id"]) < nid for c in deck + (v["areas"].get("discard") or [])):
        why = "a live card id on LD's board"
    elif keys != sorted(keys) or keys != sorted(lhf_rule.public_key(c) for c in a["deck"]):
        why = "the draw pile is not the live pile's public keys in key order"
    elif [int(c.sort_id) for c in pool] != [int(c["sort_id"]) for c in deck]:
        why = "the ranker's pool is not LD's public draw pile"
    if why:
        raise LDLeak(f"LD information leak: {why}")


def bound(live, hand: list, v: dict[str, Any], c: tuple, best_score: float) -> tuple[float, str]:
    """(U, route) for the control's play `c` (plan 2.1-2.2): LH's own preview total on a static deterministic board,
    else the total on the high board (every chance roll succeeds, Misprint at its maximum), dict route, built in the
    caller's independent context. Never `Scorer.bounds()`, which builds the low board first."""
    import rust_score as rs
    if rs.is_static_deterministic(v):
        return float(best_score), "preview"
    sc = rs.Scorer(live.node(hand), hand, view="honest")
    board, bd = sc._high_pair()  # noqa: SLF001 (rust_score stays unedited; plan 2.2)
    return float(sc._play(board, bd, tuple(c), False).total), "high"  # noqa: SLF001


def write_capture(path: Path, doc: dict) -> None:
    """One captured decision (shadow only), written whole or not at all."""
    import gzip
    import json
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("." + path.name + ".tmp")
    with gzip.open(tmp, "wt") as f:
        json.dump(doc, f)
    os.replace(tmp, path)


def time_capture(doc: dict, draws: int = D, window: dict | None = None) -> tuple[float, dict]:
    """F5: LD's whole computation (`dig`) on one captured state, single thread: (wall seconds on time.monotonic(),
    the result's ld row fields); `window` gets the timed span's t0 and t1. The live game is rebuilt from the snapshot as
    the clone source only."""
    import rust_score as rs
    game = rs.game_from_dict(doc["d"])

    class _Cache:
        pass

    class _RW:
        cache = _Cache()

        @staticmethod
        def forced_card_index():
            return doc["forced"]
    _RW.cache.game = game
    table = [type("FA", (), {"action_type": t, "card_target": tuple(c)})() for t, c in doc["table"]]
    p = LDHand(*LH_VAR, mode=True, draws=draws)
    p.start(int(doc["deal"]))
    p.last_best = ((), doc["best_score"])
    p.last_f = None if doc["path"] == "lh2" else {"path": doc["path"], "aside": ""}
    t0 = time.monotonic()
    ld = p.dig(_RW(), doc["d"], table, doc["mask"], int(doc["out"]), int(doc["k"]))
    t1 = time.monotonic()
    if window is not None:
        window.update(t0=t0, t1=t1)
    return t1 - t0, {k: ld[k] for k in ("u", "level", "chosen", "evals", "cands")}


LH_VAR = (8, 2, 4, False, 8)                 # the arm's lh_var (rust_scripted_shop ARMS), for the F5 timer


def pick(scores: dict[tuple, float]) -> tuple:
    """The highest mean score; ties to fewer cards discarded, then the smaller sorted slot tuple."""
    return min(scores, key=lambda t: (-scores[t], len(t), t))


class LDHand(lhf_rule.LHFHand):
    """LHF (`LHFHand(*lh_var)`) plus LD at last-hand all-zero plays (module docstring). `mode`: True acts, "shadow"
    logs what LD would do and returns the control's index."""

    def __init__(self, *lh_var, mode: bool | str = True, draws: int = D) -> None:
        if mode not in MODES:
            raise ValueError(f"LD mode {mode!r}, expected one of {MODES}")
        super().__init__(*lh_var)
        self.ld_mode, self.ld_draws = mode, int(draws)
        self.ld_counts = dict.fromkeys(COUNTERS, 0)
        self.ld_log: list[dict] = []
        self.last_ld: dict | None = None

    def start(self, deal: int) -> None:
        super().start(deal)
        self.ld_counts = dict.fromkeys(COUNTERS, 0)
        self.ld_log = []
        self.last_ld = None

    def choose(self, rw, d: dict[str, Any], table: list, mask):
        k = self.k
        out = super().choose(rw, d, table, mask)
        self.last_ld = None
        if not self.candidate(d, table, out):
            return out
        t0 = time.perf_counter()
        ld = self.dig(rw, d, table, mask, out, k)
        ld["seconds"] = time.perf_counter() - t0
        self.last_ld = ld
        self.ld_counts["candidates"] += 1
        self.ld_counts["evals"] += ld["evals"]
        if ld["row"] == "declined":
            self.ld_counts["declined"] += 1
            return out
        self.ld_counts["triggers"] += 1
        if self.ld_mode is True:
            self.ld_counts["acted"] += 1
            return ld["action"]
        if os.environ.get(CAPTURE_ENV):              # F5: the state LD's computation reads, for single-thread timing
            ld["capture"] = {"d": d, "k": k, "out": out, "forced": rw.forced_card_index(), "mask": [bool(x) for x in mask],
                             "table": [[int(t.action_type), list(t.card_target or ())] for t in table],
                             "best_score": float(self.last_best[1]), "path": ld["path"], "draws": self.ld_draws}
        return out

    def candidate(self, d: dict[str, Any], table: list, out) -> bool:
        """The archive's candidate predicate on the live decision: a PlayHand with no step-aside, one hand left, a
        discard left, and a search whose every option is valued 0 (plain or hidden path)."""
        if out is None or self.last_reason or int(table[out].action_type) != PLAY or not self.last_options:
            return False
        f = self.last_f
        if f is not None and f.get("aside"):
            return False
        cr = d["current_round"]
        return int(cr.get("hands_left", 0)) == 1 and int(cr.get("discards_left", 0)) > 0 and \
            max(v for _, v in self.last_options) == 0

    def dig(self, rw, d: dict[str, Any], table: list, mask, out: int, k: int) -> dict[str, Any]:
        """LD at one candidate state: the guards, U, the candidates and their scores (no live state is touched)."""
        import rust_score as rs
        f = self.last_f
        path = "lh2" if f is None else str(f.get("path"))
        blind_key = str((d.get("blind") or {}).get("key", ""))
        jokers = [str(j.get("center")) for j in d["areas"].get("jokers") or []]
        forced = rw.forced_card_index()
        disc = offered_discards(table, mask, forced)
        need = int(d["blind"]["chips"]) - int(d["game"].get("chips", 0))
        c = tuple(int(i) for i in table[out].card_target)
        reasons = []
        if path == "hidden":
            reasons.append("hidden")
        if MR_BONES in jokers:
            reasons.append("mr_bones")
        if blind_key == HOOK:
            reasons.append("the_hook")
        if set(jokers) & EXCLUDED_JOKERS:
            reasons.append("excluded_class")
        if not disc:
            reasons.append("no_offered_discard")
        ld = {"path": path, "blind_key": blind_key, "need": need, "base_out": out, "c": c, "forced": forced,
              "offered_disc": [list(t) for t in disc], "board": jokers, "u": None, "u_route": "", "static": None,
              "cands": [], "level": "", "chosen": None, "action": out, "evals": 0, "ld_seeds": 0,
              "hand": [None if x.get("facing") == "back" else list(lhf_rule.public_key(x))   # declines: face-down
                       for x in d["areas"]["hand"]]}                                               # cards as None
        if path == "hidden" or blind_key == HOOK or "excluded_class" in reasons:   # no bound claim (plan F3(c))
            ld.update(row="declined", reasons=reasons)
            return ld
        with rs.rng_context("independent", lhr.seed_base(LD_SEED, k)) as used:
            v, live, hand, pool = public_board(rw.cache.game, d, forced)
            leak_check(d, v, hand, pool)
            ld["hand"] = [list(pv.public_key(x)) for x in v["areas"]["hand"]]   # the canonical public snapshot
            ld["static"] = bool(rs.is_static_deterministic(v))
            u, route = bound(live, hand, v, c, float(self.last_best[1]))
            ld["u"], ld["u_route"] = (u if math.isfinite(u) else None), route
            if ld["u"] is None:
                reasons.append("u_missing")
            elif u >= need:
                reasons.append("u_at_or_above_need")
            if not reasons:
                cands, level = candidates(len(hand), pv.keep_sets_v2(hand, c), c, disc, forced)
                ld["level"] = level
                if level == "first_largest":
                    chosen, scores = cands[0], {}
                else:
                    scores, n_eval = self.rank(live, hand, pool, cands, need, k)
                    chosen = pick(scores)
                    ld["evals"] = n_eval
                ld["cands"] = [[list(t), scores.get(t)] for t in cands]
                ld["chosen"] = list(chosen)
                ld["action"] = disc[chosen]
        assert used["used"] < lhr.SEED_SPAN, f"LD: {used['used']} preview seeds in one decision (span {lhr.SEED_SPAN})"
        ld["ld_seeds"] = used["used"]
        ld.update(row="declined" if reasons else "ld", reasons=reasons)
        if not reasons:
            j = ld["action"]
            assert mask[j] and int(table[j].action_type) == DISCARD and \
                (forced is None or forced in tuple(table[j].card_target)), "LD: an action outside the offered discards"
        return ld

    def rank(self, live, hand: list, pool: list, cands: list[tuple], need: int, k: int) -> tuple[dict, int]:
        """Each candidate's mean `min(1, best / need)` over D draws from the public pool (plan 2.7), candidates in
        lexicographic order, one generator per decision."""
        rng = np.random.default_rng([LD_SEED, int(k)])
        scores, n_eval = {}, 0
        for t in cands:
            gone = set(t)
            kept = [h for i, h in enumerate(hand) if i not in gone]
            m = min(len(t), len(pool))
            tot = 0.0
            for _ in range(self.ld_draws):
                pos = [int(p) for p in rng.choice(len(pool), size=m, replace=False)] if m else []
                nh = kept + [pool[p] for p in pos]
                best = lhr.honest_best_play(live, nh, pv.structural_combos_v2(nh))[1] if nh else 0
                tot += min(1.0, best / need)
                n_eval += 1
            scores[t] = tot / self.ld_draws
        return scores, n_eval

    def note(self, seed: int, step: int, k: int, d: dict, table: list, a_net: int, a_lh: int, seconds: float) -> None:
        """The control's `lh_log` row (the saved baseline index), then LD's `ld_log` row with the executed action."""
        ld = self.last_ld
        super().note(seed, step, k, d, table, a_net, a_lh if ld is None else ld["base_out"], seconds)
        if ld is None:
            return
        base = {f: self.log[-1].get(f) for f in BASE_FIELDS}   # the control's lh_log row, joined into the LD row
        t = lambda i: (int(table[i].action_type), " ".join(map(str, table[i].card_target or ())))  # noqa: E731
        cr = d["current_round"]
        self.ld_log.append({
            "row": ld["row"], "reasons": list(ld["reasons"]), "seed": seed, "step": step, "k": k,
            "ante": int(d["round_resets"]["ante"]), "blind_key": ld["blind_key"], "need": ld["need"],
            "hands_left": int(cr.get("hands_left", 0)), "discards_left": int(cr.get("discards_left", 0)),
            "n_hand": len(d["areas"]["hand"]), "path": ld["path"], "mode": "shadow" if self.ld_mode == "shadow" else "act",
            "u": ld["u"], "u_route": ld["u_route"], "static": ld["static"], "best_score": float(self.last_best[1]),
            "forced": ld["forced"], "offered_disc": ld["offered_disc"], "board": ld["board"], "hand": ld["hand"],
            "cands": ld["cands"], "level": ld["level"], "chosen": ld["chosen"],
            "would_type": t(ld["action"])[0], "would_targets": t(ld["action"])[1],
            "base_type": t(ld["base_out"])[0], "base_targets": t(ld["base_out"])[1],
            "exec_type": t(a_lh)[0], "exec_targets": t(a_lh)[1], "acted": int(a_lh != ld["base_out"]),
            "base_index": int(ld["base_out"]), "exec_index": int(a_lh), **base,
            "evals": ld["evals"], "ld_seeds": ld["ld_seeds"], "seconds": round(ld["seconds"], 3)})
        if ld.get("capture") is not None:
            write_capture(Path(os.environ[CAPTURE_ENV]) / f"{self.deal}_{step}.json.gz",
                          {**ld["capture"], "deal": self.deal, "step": step, "row": self.ld_log[-1]})

    def before_live(self, rw, seed: int, step: int, fa) -> None:
        """The play loop's hook with the final executed table entry (after every replacement): LHF's own record, then
        that entry's type and targets on this step's ld_log row (`live_type`, `live_targets`), the execution record the
        Round 31 checker binds every acted row to (code review r2 item 1)."""
        super().before_live(rw, seed, step, fa)
        if self.ld_log and self.ld_log[-1]["step"] == int(step):
            self.ld_log[-1].update(live_type=int(fa.action_type),
                                   live_targets=" ".join(str(int(i)) for i in fa.card_target or ()))

    def row_fields(self) -> dict[str, int]:
        return {**super().row_fields(), **{f"ld_{k}": v for k, v in self.ld_counts.items()}}
