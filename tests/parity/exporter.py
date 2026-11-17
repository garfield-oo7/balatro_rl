"""The tape-aware exporter (Stage 2 step 1; plan section 5 A). Runs in py-42404f6 only, with the frozen checkout's
scripts on sys.path (FROZEN below).

* `Tracker` keeps the run history the converter needs (convert.History: A, M, F, shop_free). Feed it every state of a
  run in order: `observe(gs)` on each state, `before(gs, action)` just before an engine step, `after(gs)` just after.
* `Replay` replays a recorded tape from reset with 42404f6's engine step and the tracker (the Stage 0 walk tapes and
  the Stage 1 P1 / deep sidecars).
* `hook_wrapper_step` wraps `HandSummaryWrapper.step` so an env-driven walk (the golden walks) feeds the tracker without
  any change to the walk's own loop; the wrap only reads the state.
* Per-record helpers: `snap` (converted, JSON-safe), `table` (fa form), `memo` (42404f6's top-level `discards_left`:
  None before the episode's first play, else the value written by the last play, py:engine/game.py:671),
  `last_total` (`last_score_result.total`, None before any play), `score_json` (every ScoreResult field, cards as hand
  positions).
* `gz_writer`: gzip with mtime 0 and no file name, so equal content gives equal bytes on both machines.
"""
from __future__ import annotations

import dataclasses
import gzip
import io
import json
import os
import pickle
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FROZEN = Path(os.environ.get("JRU_FROZEN", os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port")))
sys.path[:0] = [str(HERE), str(ROOT / "notes" / "decisions" / "rust_port" / "stage0" / "upstream_0ca1802"),
                str(FROZEN / "scripts")]

import canon  # noqa: E402
import convert as C  # noqa: E402
from jackdaw.engine import actions as A  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402
from jackdaw.engine.game import step as py_step  # noqa: E402

PLAYING_KEYS = ("deck", "hand", "discard_pile", "played_cards_area", "pending_deck_bottom")


def forbidden(seed: int) -> bool:
    return 100000 <= seed <= 100299 or 200000 <= seed <= 200029


def gz_writer(path):
    return io.TextIOWrapper(gzip.GzipFile(filename="", mode="wb", fileobj=open(path, "wb"), mtime=0), encoding="utf-8")


def lines(path):
    op = gzip.open if str(path).endswith(".gz") else open
    with op(path, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def phase(gs) -> str:
    p = gs.get("phase")
    return p.value if hasattr(p, "value") else str(p)


def act(t):
    """Engine action from its tape form [name, field values...]."""
    cls = getattr(A, t[0])
    return cls(*[tuple(v) if isinstance(v, list) else v for v in t[1:]])


def tape(a) -> list:
    vals = [list(v) if isinstance(v, tuple) else (v.value if hasattr(v, "value") else v) for v in
            (getattr(a, f.name) for f in dataclasses.fields(a))]
    return [type(a).__name__, *vals]


def fa(a) -> list:
    return [int(a.action_type), a.entity_target, list(a.card_target) if a.card_target is not None else None]


# ---------------------------------------------------------------------------------------------------- the history
def _playing(gs) -> dict[int, Any]:
    return {c.sort_id: c for k in PLAYING_KEYS for c in gs.get(k) or []}


class Tracker:
    """Fills a convert.History from the states of one run, in order (see the module docstring)."""

    def __init__(self, hist: C.History | None = None) -> None:
        self.hist = hist if hist is not None else C.History()
        self._pre: dict | None = None

    def observe(self, gs) -> None:
        if phase(gs) == "selecting_hand":                       # A: the last selecting_hand state's blinds and streams
            rr = gs["round_resets"]
            self.hist.last_sh = {
                "round_resets": {k: C.plain(rr.get(k)) for k in C.ROUND_RESETS_KEYS},
                "bosses_used": C.plain(gs.get("bosses_used", {})),
                "boss_streams": {k: v for k, v in gs["rng"].state.items() if C.BOSS_STREAMS.fullmatch(str(k))}}

    def before(self, gs, action) -> None:
        self.observe(gs)
        pre = {"phase": phase(gs), "playing": set(_playing(gs)), "action": action,
               "shop": {c.sort_id for c in gs.get("shop_cards") or []},
               "pack": {c.sort_id for c in gs.get("pack_cards") or []},
               "dna": any(j.center_key == "j_dna" for j in gs.get("jokers") or []),
               "coupons": C.coupons_fired(gs), "cryptid": False}
        if isinstance(action, A.UseConsumable) and action.card_index < len(gs.get("consumables") or []):
            pre["cryptid"] = gs["consumables"][action.card_index].center_key == "c_cryptid"
        if isinstance(action, A.PickPackCard) and action.card_index < len(gs.get("pack_cards") or []):
            pre["cryptid"] = gs["pack_cards"][action.card_index].center_key == "c_cryptid"
        self._pre = pre

    def after(self, gs) -> None:
        pre, self._pre = self._pre, None
        h = self.hist
        new = set(_playing(gs)) - pre["playing"]
        for sid in new:
            # F: the add_to_deck route (schema :164, card.lua:568-575): bought, picked from a Standard pack, or made by
            # Cryptid or DNA. Marble Joker, Certificate, Familiar, Grim and Incantation cards stay false.
            if sid in pre["shop"] or sid in pre["pack"] or pre["cryptid"] or \
                    (isinstance(pre["action"], A.PlayHand) and pre["dna"] and sid not in pre["shop"]):
                h.added.add(sid)
        ph = phase(gs)
        if pre["phase"] == "selecting_hand" and ph == "round_eval" and gs.get("last_blind_was_boss"):
            h.most_played = C.rust_most_played(gs)               # M: Rust freezes it at the boss defeat
        if pre["phase"] == "round_eval" and ph == "shop":        # SF: Rust sets it when a Coupon Tag fires at the
            h.shop_free = C.coupons_fired(gs) > pre["coupons"]   # shop's creation and clears it at the next cash out

    def step(self, gs, action):
        """One 42404f6 engine step with the history kept; returns the (same, mutated) state."""
        self.before(gs, action)
        gs = py_step(gs, action)
        self.after(gs)
        return gs


def hook_wrapper_step(wrapper_cls, tracker_of):
    """Wrap `wrapper_cls.step` (HandSummaryWrapper) so `tracker_of(env)` sees every engine step: observe-only. Returns
    the original method (restore with `wrapper_cls.step = original`)."""
    from jackdaw.env.action_space import factored_to_engine_action
    original = wrapper_cls.step

    def step(self, action):
        tr = tracker_of(self)
        raw = self.raw_state
        table = self.action_table
        if tr is not None and int(action) < len(table):
            tr.before(raw, factored_to_engine_action(table[int(action)], raw))
            out = original(self, action)
            tr.after(self.raw_state)
            return out
        return original(self, action)
    step.__wrapped__ = original
    wrapper_cls.step = step
    return original


class Replay:
    """A run replayed from reset by 42404f6's engine step, with the history kept."""

    def __init__(self, gs, env=None) -> None:
        self.gs, self.env = gs, env
        self.tracker = Tracker()
        self.hist = self.tracker.hist
        self.tracker.observe(gs)

    @classmethod
    def stage0(cls, seed: int) -> "Replay":
        """The Stage 0 walk start (stage0/walk_py.py): BalatroGymnasiumEnv(DirectAdapter).reset(seed)."""
        from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
        assert not forbidden(seed)
        card_module.reset_sort_id_counter()
        env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter)
        env.reset(seed=seed)
        return cls(env._inner._adapter._gs, env)  # noqa: SLF001

    @classmethod
    def p1(cls, head: dict) -> "Replay":
        """The Stage 1 P1 tape start (stage1/testdata/tapes_py.py): RunWrapper(make_base_env(full_combos, actions))."""
        import balatro_wrappers as bw
        assert not forbidden(head["seed"])
        card_module.reset_sort_id_counter()
        env = bw.RunWrapper(bw.make_base_env(full_combos=head["full_combos"], actions=head["actions"]))
        env.reset(seed=head["seed"])
        return cls(env.unwrapped._inner._adapter._gs, env)  # noqa: SLF001

    def step(self, action_tape) -> None:
        self.gs = self.tracker.step(self.gs, act(action_tape))
        self.tracker.observe(self.gs)


# ---------------------------------------------------------------------------------------------------- per record
def snap(gs, hist: C.History | None, off=frozenset()) -> dict:
    """The converted state, JSON-safe (canon's non-finite float form), as written to the data files."""
    return json.loads(json.dumps(canon.to_json_compatible(C.convert(gs, hist, off))))


def obs_record(gs) -> dict:
    """The 42404f6 state fields that seed the obs_compat layer's last-round record on an installed state (Stage 2
    council round 1, Sol objection 2; scripts/obs_compat.py `ObsCompat.installed(record)`). State fields only, never an
    observation column: the blind 42404f6 still holds out of round (it keeps the beaten blind to the next SelectBlind,
    game.py:179) with the fields its encoder reads (observation.py:749-764, 802-813), the chips, hands and discards it
    still holds (it resets them at SelectBlind, game.py:180, run_init.py:382-383), the phase and the pack's return
    phase. JSON-safe (canon's non-finite float form)."""
    b = gs.get("blind")
    blind = None
    if b is not None:
        cfg = getattr(b, "debuff_config", {}) or {}
        blind = {"key": b.key, "chips": b.chips, "mult": float(b.mult), "boss": bool(b.boss),
                 "disabled": bool(b.disabled), "debuff_suit": cfg.get("suit"), "debuff_face": cfg.get("is_face") == "face"}
    cr = gs.get("current_round", {})
    ret = gs.get("shop_return_phase")
    rec = {"phase": phase(gs), "blind": blind, "chips": gs.get("chips", 0), "hands_left": int(cr.get("hands_left", 0)),
           "discards_left": int(cr.get("discards_left", 0)),
           "pack_return_phase": None if ret is None else (ret.value if hasattr(ret, "value") else str(ret))}
    return json.loads(json.dumps(canon.to_json_compatible(rec)))


def memo(gs):
    v = gs.get("discards_left")
    return None if v is None else int(v)


def last_total(gs):
    r = gs.get("last_score_result")
    return None if r is None else int(r.total)


def table(env) -> list:
    tab = env.action_table if hasattr(env, "action_table") else env.unwrapped._action_table  # noqa: SLF001
    return [fa(a) for a in tab]


def score_json(res, hand: list, jokers: list) -> dict:
    """Every ScoreResult field (py:engine/scoring.py:134-172). Cards are given as positions: scoring_cards and
    cards_destroyed in `hand` (the hand the Scorer froze), jokers_removed in `jokers`, matched by sort_id (the scorer
    works on thawed copies)."""
    hpos = {c.sort_id: i for i, c in enumerate(hand)}
    jpos = {c.sort_id: i for i, c in enumerate(jokers)}
    return {"hand_type": str(res.hand_type), "scoring_cards": [hpos.get(c.sort_id) for c in res.scoring_cards],
            "chips": res.chips, "mult": res.mult, "total": res.total, "dollars_earned": res.dollars_earned,
            "debuffed": bool(res.debuffed), "breakdown": [str(b) for b in res.breakdown],
            "jokers_removed": [jpos.get(c.sort_id) for c in res.jokers_removed],
            "cards_destroyed": [hpos.get(c.sort_id) for c in res.cards_destroyed], "saved": bool(res.saved),
            "joker_creates": _creates_json(res.joker_creates, hpos)}


def _creates_json(v, hpos):
    """joker_creates (a list of dicts; DNA's entry holds the copied Card): cards as {front, center, hand_pos}."""
    from jackdaw.engine.card import Card
    if isinstance(v, Card):
        return {"card": {"front": v.card_key, "center": v.center_key, "hand_pos": hpos.get(v.sort_id)}}
    if isinstance(v, dict):
        return {str(C.plain(k)): _creates_json(x, hpos) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_creates_json(x, hpos) for x in v]
    return canon.to_json_compatible(C.plain(v))


class Guard:
    """The live state's fingerprint (one pickle per top-level key) must not change in the block; the process-wide
    sort_id counter is put back (a hypothetical scoring that creates a card moves it; the frozen code does the same)."""

    def __init__(self, raw):
        self.raw = raw

    def __enter__(self):
        self.fp = {k: pickle.dumps(v, protocol=pickle.HIGHEST_PROTOCOL) for k, v in self.raw.items()}
        self.counter = card_module._sort_id_counter  # noqa: SLF001
        return self

    def __exit__(self, *exc):
        self.moved = card_module._sort_id_counter != self.counter  # noqa: SLF001
        card_module._sort_id_counter = self.counter  # noqa: SLF001
        after = {k: pickle.dumps(v, protocol=pickle.HIGHEST_PROTOCOL) for k, v in self.raw.items()}
        changed = sorted(k for k in set(self.fp) | set(after) if self.fp.get(k) != after.get(k))
        if changed and exc[0] is None:
            raise AssertionError(f"export changed the live state: {changed}")
        return False
