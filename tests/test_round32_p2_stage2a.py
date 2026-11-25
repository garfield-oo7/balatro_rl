"""Round 32 Phase 2 build stage 2a: acceptance tests for Q1-Q9 of `notes/decisions/rust_port/round32/p2_stage2a_brief.md`.

These tests are the bar. They were written before any stage 2a code existed and shown red at the head before the build.
A separate build child makes them pass without editing an assertion. Each test calls `_need` on a stage 2a module first,
so a missing module or name fails that test alone, with a message that names its property.

Data (brief, "Firewall and limits"). Round 24 development states (`archive/round24/replay_c2/exits`) and states derived
from them by edits of the public part or by engine steps; synthetic allocation frames, receipts and capture-shaped
documents. No Phase 1 state and no Phase 1 result file is read: during every test, opening a path under
`runs/round32_phase1` or the Phase 1 result `phase1_result_v2.json.gz` raises.

The reference. Every arm trace is checked by replaying it, step by step, from the test's own `round32_p2_map.rebuild` of
the same public part, descriptor and draw, against a test-side reference built from the frozen pieces only:
`round32_rr_bare.fire` and `ao_apply` (stage 1), `round24_clear.policy_step` on A4 item 6's preview copy
(`round32_p2_map.preview_deck`, seed `<draw>/P<t>`), `round32_rules` (T*, U_T as amended by A1, L_T, L_S, fits T*) and
the plan's S32. A step the reference cannot explain fails the test; outcomes, exit cash, the preview counter and the
flags are derived from the replay, never read from the result's own labels.

Interfaces bound here (the brief leaves these open; each is a reading chosen here and binds the build). Amendment A6 v3
(`notes/decisions/rust_port/round32/amendment_A6.md`, frozen 25 Nov 2026) freezes the score-relevant readings; the items
it decides are named where they bind ("A6 n").

B1 `round32_p2_arms.play_pair(public, descriptor, bank, draw) -> dict` (JSON-able). `public` is an expanded public record
   (`round32_capture.split(snapshot)[0]`), `descriptor` the stage 1 descriptor (A4 item 9) with "cells" (A4 item 5
   target strings, `A<ante>-<Small|Big|Boss>`), `bank` "A" or "B", `draw` an int. The draw string is
   `round32-p2-<bank>:<draw>`; R's surrogate deal is the first eight bytes, big-endian, of SHA-256 of
   `round32-rr78-v1:<bank>:<draw>`, with the descriptor's visit. The result:
     {"token": descriptor token, "status": "ok" | "unsupported", "reason": str | None,
      "cash_diff": treatment exit cash - control exit cash (int) | None,
      "control": ARM, "treatment": ARM}
     ARM = {"start_hash": the rebuilt state's state_hash before the arm acts, "trace": [STEP],
            "results": {cell: {"outcome": "cleared" | "not_cleared" | "unsupported", "reason": str | None,
                               "save": bool}} with exactly the requested cells,
            "exit_cash": dollars when the qualifying visit's NextRound is stepped (int) | None,
            "flags": {"refused_recorded", "refused_rr78", "refused_first_action", "face_down", "bones_save"} (bools;
                      refused_recorded is the OR of the two refusal kinds, which the table reports separately, A6 6),
            "hand_decisions": the arm's P32 hand-decision count (plays and discards)}
     STEP = {"action": a `jackdaw.engine.actions` class name, "fields": dataclasses.asdict(action) (lists allowed for
             tuples, None and [] equal for target fields), "hash": state_hash after the step}
   A pair whose either arm meets an unsupported condition stops there (A6 7): it is "unsupported" with that condition's
   reason, the traces may end at that point, and every cell of both arms is "unsupported" (no score). A map refusal
   (`Unsupported`, `Unscorable`) is returned the same way with the map's own message, never raised. Pair reasons
   (A6 12): "private history" (A3 items 2 and 6 as amended by A5; A6 11's Ox), "control refusal: <guard>" for a refused
   required control action (plan 6.2), and this reference's own strings for the other stops: "blind progression"
   (A6 21), "unknown targeting" (A6 22), "unreconstructable preview" (A4 item 6). "outside horizon" marks only a
   requested cell outside the horizon (pair status unaffected).
B2 The trace of an arm is the whole draw (A6 7): the qualifying visit, then P32 from the next blind until the first state
   that is `game_over` or the `round_eval` of the horizon's last blind (no CashOut after it). Each blind's cell is bound
   at entry and must be the next cell of the horizon (A6 21). The requested cells only label results (A4 item 9):
   changing them leaves both traces identical.
B3 `round32_p2_arms.isolation_state(public, descriptor) -> hashable`: the process RNG states (`random`, numpy's global
   generator) and the canonical bytes of the two inputs. `play_pair` raises AssertionError when it changes around a
   continuation (plan 6.5, section 10). AO v1 is applied through `round32_rr_bare.ao_apply` (stage 1, imported).
B4 `round32_p2_arms.u_t(game, area, index) -> tuple[int, ...] | None`: U_T (plan 4.2 with A1) for the consumable at
   `area`[index] on the game's visible hand: the chosen tuple of hand positions, () for an untargeted card, None when
   no legal preferred tuple exists. `round32_p2_arms.pack_pick(rule, game)`: the next PickPackCard or SkipPack of the
   rule's frozen pack selector (K2, K5, K7, K9) at an open pack, from the pack's current public state (A6 22).
B5 `round32_p2_policy.hand_decision(game, draw_seed, t)`: the P32 PlayHand or Discard at hand decision t (A4 items 2
   and 6); it does not step or change `game`. `round32_p2_policy.s32_buys(game) -> list`: S32's buys on the shelf, each
   stepped on `game` and returned. `round32_p2_policy.horizon(public) -> [cell]`: the horizon's cells in order.
B6 `round32_p2_dispatch`:
   - `work_units(allocation) -> [{"rule", "copy", "deal", "hash", "units": [A4 unit keys]}]`: one per rule and anchor
     (rule, copy, deal) holding a selected unit of either label, ordered by its smallest selected unit hash, ties by
     numeric rule id (A4 item 8).
   - `prepare(rule, docs, first, gate) -> {"ok", "reason", "public", "descriptor"}`: the join and the scorability gate
     for one anchor. `docs` is one game's {"records", "public", "hidden"} documents (the capture writer's shapes, as
     `round32_replay_gate` reads them); `first` the Phase 1 decision key [step, order, kind]; `gate` the replay gate's
     verdict, "pass", "fail" or "incomplete". Not ok (A6 12): the checker's "reconstruction gap", "unsupported" or
     "private history", or "control lacks RR78" (plan 6.2) when the gate is not "pass" and the anchor's visit runs an
     adapter RR78 decision; "public" and "descriptor" are then None.
   - `choose_D(receipt, remaining_cap, workers, frames=None) -> {"D", "loss_cap", "clear_cap", "work_units",
     "forecast_seconds", "shortfall", "workers", "host"}`; `frames` defaults to `round32_p2_alloc.load_frames()`;
     `remaining_cap` is the hard cap less every launch charge (A6 17). The forecast counts every allocated work unit
     and divides by the receipt's unit count (A6 4, 18). D fits when forecast <= 0.8 x remaining_cap (A6 2). If D = 32
     does not fit at the full caps, the caps c = 599, 598, ..., 1 are tried in turn with `allocate(frames, c, c)`; the
     first with at least one work unit whose D = 32 forecast fits is taken; none gives a shortfall with D None (A6 3).
     Raises ValueError on a receipt that is incomplete, lacks a field, has D other than 32, banks other than A and B,
     a timed unit without active seconds, non-positive or non-finite times, or a worker count other than `workers`
     (A6 18). It never changes the receipt.
   - `deny(roots)`: installs, in the calling process, a refusal of every open or listing under `roots` (A6 15).
   - `worker_argv(deny) -> [str]`: the argv of one scoring worker process, `--deny ROOT` for each root; the
     dispatcher spawns every worker through this module attribute, with no inherited descriptor beyond stdin, stdout
     and stderr (A6 15). The worker reads one JSON object {"public", "descriptor", "D"} on stdin and writes {"token",
     "pairs": {"A": [pair], "B": [pair]}} on stdout, pairs for draws 0..D-1.
   - CLI `round32_p2_dispatch.py {timing,run} --units UNITS.json --out OUT --ledger LEDGER.jsonl --workers W
     --cap-seconds S [--d-log DLOG.json] [--deny ROOT ...]`, also callable as `main(argv)`.
     UNITS.json lists the allocation's work units after `prepare`: {"unit", "rule", "hash", "copy", "deal", "firing",
     "ok", "reason", "public", "descriptor"} (dispatcher-private; "public" and "descriptor" None when not ok). A unit
     that is not ok is never played; exit.json lists it under "refused" with its reason (A6 18).
     timing: the timing list is the first 20 ok units by (hash, numeric rule id), or every ok unit if fewer, played at
     D = 32 with both banks; no ok unit is a shortfall (exit status "shortfall", no complete receipt). It writes
     `timing_receipt.json` {"complete", "D": 32, "banks": ["A", "B"], "workers", "host" (socket.gethostname()),
     "units": [the timing list in order], "active_seconds": {unit: s}, "sum_active_seconds", "wall_seconds"}.
     run: DLOG.json is the allocation log, `choose_D`'s result; a run whose host or --workers differs from it is
     refused. Every ok unit is played at its "D". OUT keeps a binding of the implementation, units, banks, D, forecast
     and caps; a later run on the same OUT with the same binding reuses only finished units, and with another binding
     is refused, spawning nothing and changing no unit file (A6 20).
     Every worker is denied the --deny roots and the dispatcher's units file, allocation log and OUT (A6 15).
     OUT holds `units/<unit>.json` (run mode: {"unit", "token", "pairs"}), `workers.jsonl` (one diagnostic row per
     worker process: {"unit", "pid", "host", "mode", "active_seconds", "status"}) and, last, `exit.json` ({"mode",
     "status": "complete" | "capped" | "interrupted" | "failed" | "refused" | "shortfall", "finished", "missing",
     "refused"}). LEDGER.jsonl is the host's launch ledger, shared by every timing and run launch: one row per launch
     that spawned a worker, {"mode", "host", "wall_seconds", "status"}, charged from the first worker spawn to the last
     worker's end. The hard cap S is spent by the sum of every row's wall_seconds; per-worker seconds are never summed
     against it (A6 17). In run mode the sum of run-mode rows also stops at 1.5 x DLOG's forecast_seconds. At the
     earlier limit dispatch stops, in-flight workers are killed and unfinished units are missing. SIGTERM to the
     dispatcher kills in-flight workers, charges the launch and exits "interrupted" (unfinished units stay for a
     resume). A worker that ends non-zero without being killed by the dispatcher (an isolation AssertionError) stops
     Phase 2: in-flight workers are killed, nothing more is dispatched, the exit status is "failed" (A6 20).

Readings of the brief, stated where they bind:
- Q1. The null rule is rule and candidate None (A6 16): the treatment runs the control's route (the recorded first
  decision on engine legality alone, RR78 refusals unsupported), so the two arms must be identical. A candidate equal
  to the recorded action is not the null rule.
- Q4/Q5. In the qualifying visit, S32 means its buy loop on the shelf the arm faces, then the exit sequence; at kind (c)
  and for K12's treatment there is none. A tag-opened pack is closed with SkipPack (A6 1). K1 is BuyAndUse when the
  engine accepts it, else BuyCard then UseConsumable (A6 5). After a supported candidate sequence, a non-null treatment
  replays the recorded first decision only if the engine accepts it and its debit (the current offer's price or the
  current reroll cost, a free reroll no debit) is at most the displayed cash; otherwise it is refused under A4 item 1
  (A6 19). K4's use is one try at the first hand decision of the next blind (A6 9). Pack selectors read the pack's
  current state at every pick (A6 13, 22).
- Q6/Q7. A blind is cleared when the arm reaches `round_eval` after it, a Mr. Bones save included (A4 item 3, A6 8); the
  save is the chips at `round_eval` below the blind's requirement. The Ox is checked on the active blind after
  SelectBlind: enabled with an inexact value is "private history", disabled (Chicot) is scored (A6 11).
- Q8. "fits" is forecast <= 0.8 x the remaining cap, tested at equality and on both sides (A6 2).
"""
from __future__ import annotations

import copy
import dataclasses
import functools
import gzip
import hashlib
import importlib
import itertools
import json
import os
import random
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import jackdaw.engine.actions as A  # noqa: E402
import joker_order_rule as jor  # noqa: E402
import round24_clear as r24  # noqa: E402
import round32_capture as rc  # noqa: E402
import round32_p2_alloc as alloc  # noqa: E402
import round32_p2_map as pm  # noqa: E402
import round32_rr_bare as rb  # noqa: E402
import round32_rules as rules  # noqa: E402
import rust_score as rs  # noqa: E402
from jackdaw.core.game import Game, _from_json  # noqa: E402

HOME = Path.home() / "personal_projects" / "balatro_rl"
DEV_DIR = HOME / "archive" / "round24" / "replay_c2" / "exits"
FORBIDDEN = (os.path.join("runs", "round32_phase1"), "phase1_result_v2.json")
ROSTER = ("K1", "K2", "K4", "K5", "K7", "K9", "K11", "K12")
PRIVATE = ("j_fortune_teller", "j_satellite")
CELLS = ("Small", "Big", "Boss")
NR = {"type": "NextRound", "entity_sid": None, "target_sids": []}
STOP = {"rerolls": 0, "next": "stop:floor", "sell_sid": None, "buy_sid": None}
OUTCOMES = ("cleared", "not_cleared")
DRAWS = (("A", 0), ("B", 1))

# ------------------------------------------------------------------------------------------------ firewall
_GUARD = {"on": False}


def _audit(event, args):
    if not _GUARD["on"] or event != "open" or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    s = os.fsdecode(args[0])
    if any(f in s for f in FORBIDDEN):
        raise PermissionError(f"stage 2a firewall: a test opened the Phase 1 path {s}")


sys.addaudithook(_audit)


@pytest.fixture(autouse=True)
def _firewall():
    _GUARD["on"] = True
    try:
        yield
    finally:
        _GUARD["on"] = False


BEHAVIOUR = {
    "Q1": "the two arms must start from one rebuilt state per draw and differ only by the rule's action",
    "Q2": "the scoring worker must see only the public state and the allowlisted descriptor, and no capture path",
    "Q3": "P32's hand decisions must follow the preview copy of A4 item 6 and ignore the live arm's hidden state",
    "Q4": "S32 and the exit sequence must follow plan 6.2 and 6.3 at every anchor kind",
    "Q5": "the treatment must execute each roster rule's section 4.3 action and pick/use sequence",
    "Q6": "each requested target must get one reach-and-clear result over the frozen horizon",
    "Q7": "an unsupported condition must give its frozen reason and no score",
    "Q8": "the dispatcher must gate, join, resume, cap and choose D as plan 6.6 and A4 items 8-9 say",
    "Q9": "isolation_state must be asserted unchanged around every continuation",
}


def _need(prop: str, module: str, *names: str):
    try:
        m = importlib.import_module(module)
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"{prop}: scripts/{module}.py cannot be imported ({type(e).__name__}: {e}); {BEHAVIOUR[prop]}",
                    pytrace=False)
    missing = [n for n in names if not hasattr(m, n)]
    if missing:
        pytest.fail(f"{prop}: {module} lacks {missing}; {BEHAVIOUR[prop]}", pytrace=False)
    return m


def _fail(prop: str, bad: list, total: int, what: str) -> None:
    assert not bad, f"{prop}: {what}: {len(bad)} of {total}; first {bad[:4]}"


# ------------------------------------------------------------------------------------------------ development data
@functools.lru_cache(maxsize=None)
def _dev_paths() -> tuple[Path, ...]:
    return tuple(sorted(DEV_DIR.glob("*.json.gz")))


def _need_dev() -> None:
    if len(_dev_paths()) < 100:
        pytest.skip(f"Round 24 development states absent ({DEV_DIR})")


@functools.lru_cache(maxsize=None)
def _dev_doc(i: int) -> dict:
    return json.load(gzip.open(_dev_paths()[i]))


def _ex(i: int, j: int) -> dict:
    return _dev_doc(i)["exits"][j]


def _pub(i: int, j: int, dollars: int | None = None) -> dict:
    p = copy.deepcopy(rc.split(_ex(i, j)["snapshot"])[0])
    if dollars is not None:
        p["game/dollars"] = int(dollars)
    return p


def _plain(pub: dict) -> bool:
    return not pub["sets/used_vouchers"] and not {c["center"] for c in pub["areas/jokers"]} & set(PRIVATE)


def _desc(visit: int, *, kind: str = "a", first=None, rr78=None, rule=None, cand=None, cells=None,
          token: str = "u-0001") -> dict:
    return {"token": token, "shape": "shop", "kind": kind, "visit": int(visit), "rule": rule, "candidate": cand,
            "first_action": copy.deepcopy(first or NR), "rr78": copy.deepcopy(rr78), "cells": list(cells or [])}


def _action(t: str, sid=None, targets=()) -> dict:
    return {"type": t, "entity_sid": None if sid is None else int(sid), "target_sids": [int(x) for x in targets]}


def _late(pub: dict, slot: str, ante: int = 8, boss: str | None = None) -> dict:
    """A synthetic late anchor: the shop before `slot` of `ante` (earlier slots defeated)."""
    p = copy.deepcopy(pub)
    p["round_resets/ante"] = ante
    st = {s: "Upcoming" for s in CELLS}
    for s in CELLS[:CELLS.index(slot)]:
        st[s] = "Defeated"
    p["round_resets/blind_states"] = st
    p["game/blind_on_deck"] = slot
    if boss:
        p["round_resets/blind_choices"] = dict(p["round_resets/blind_choices"], Boss=boss)
    return p


def _cell_name(i: int) -> str:
    return f"A{i // 3 + 1}-{CELLS[i % 3]}"


def _horizon(public: dict) -> list[str]:
    o, _ = rc.next_blind_of({"round_resets": {"ante": public["round_resets/ante"],
                                              "blind_states": public["round_resets/blind_states"]}})
    first = o - 1
    return [_cell_name(i) for i in range(first, min(3 * (first // 3 + 2) - 1, 23) + 1)]


def _seed(bank: str, draw: int) -> str:
    return f"round32-p2-{bank}:{int(draw)}"


def _surrogate(bank: str, draw: int) -> int:
    return int.from_bytes(hashlib.sha256(f"round32-rr78-v1:{bank}:{int(draw)}".encode()).digest()[:8], "big")


def _rebuild(public: dict, desc: dict, bank: str, draw: int):
    return pm.rebuild(copy.deepcopy(public), copy.deepcopy(desc), _seed(bank, draw))


def _game_of(d: dict) -> Game:
    return Game.from_dict(_from_json(copy.deepcopy(d)))


def _cards_by_center() -> dict:
    out: dict = {}
    for i in range(min(120, len(_dev_paths()))):
        for ex in _dev_doc(i)["exits"]:
            for a in ("shop_jokers", "consumables", "jokers", "shop_booster", "shop_vouchers"):
                for c in ex["snapshot"]["areas"][a]:
                    out.setdefault(c["center"], c)
    return out


_CARDS = functools.lru_cache(maxsize=None)(_cards_by_center)


def _candidate(rule: str, pub: dict):
    """The rule's frozen choice at a public shop state (plan 4.2-4.3, the same reads as `round32_rules`): the
    descriptor action, or None."""
    cash, free = int(pub["game/dollars"]), len(pub["areas/consumables"]) < 2
    if rule == "K1":
        t = rules.t_star(pub)
        hit = [c for c in pub["areas/shop_jokers"] if t and c["center"] == rules.PLANET[t]]
        return _action("BuyCard", hit[0]["sort_id"]) if hit and int(hit[0]["costs"]["cost"]) <= cash and free else None
    if rule == "K4":
        hit = [c for c in pub["areas/shop_jokers"] if c["center"] in rules.L_T and int(c["costs"]["cost"]) <= cash]
        return _action("BuyCard", hit[0]["sort_id"]) if hit and free else None
    kinds = {"K2": "Celestial", "K5": "Arcana", "K7": "Standard", "K9": "Spectral"}
    if rule in kinds:
        hit = [c for c in pub["areas/shop_booster"] if rules.pack_kind(c["center"]) == kinds[rule]
               and int(c["costs"]["cost"]) <= cash]
        return _action("OpenBooster", hit[0]["sort_id"]) if hit else None
    if rule == "K11":
        hit = [c for c in pub["areas/shop_vouchers"] if c["center"] in rules.L_V
               and int(c["costs"]["cost"]) <= cash - 25]
        return _action("RedeemVoucher", hit[0]["sort_id"]) if hit else None
    raise KeyError(rule)


@functools.lru_cache(maxsize=None)
def _rule_anchors(rule: str, n: int = 2, files: int = 120) -> tuple:
    """(i, j, dollars) of the first `n` development exits (no private joker, no owned voucher) where `rule`'s choice
    selects an offer at the exit, with cash raised to 40 where needed; for K12, exits where a Reroll takes cash from 25
    or more to below 25 (cash set to 25 + price - 1)."""
    out = []
    for i in range(min(files, len(_dev_paths()))):
        for j, ex in enumerate(_dev_doc(i)["exits"]):
            pub = rc.split(ex["snapshot"])[0]
            if not _plain(pub):
                continue
            if rule == "K12":
                price = int(pub["current_round/reroll_cost"])
                if int(pub["current_round/free_rerolls"]) == 0 and price >= 1:
                    out.append((i, j, 25 + price - 1))
            else:
                dollars = max(int(pub["game/dollars"]), 40)
                if _candidate(rule, {**pub, "game/dollars": dollars}) is not None:
                    out.append((i, j, dollars))
            if len(out) == n:
                return tuple(out)
            if out and out[-1][0] == i:
                break                                   # anchors from different games
    return tuple(out)


def _rule_case(rule: str, k: int, cells=None):
    """(public, descriptor) of `rule` at its k-th anchor: an exit with a recorded RR78 stop, or for K12 a Reroll."""
    anchors = _rule_anchors(rule)
    assert len(anchors) > k, f"Q5 test construction: only {len(anchors)} {rule} anchors in the development states"
    i, j, dollars = anchors[k]
    pub = _pub(i, j, dollars)
    hz = _horizon(pub)
    if rule == "K12":
        return pub, _desc(_ex(i, j)["visit"], first=_action("Reroll"), rule="K12", cand=dict(NR), cells=cells or hz)
    return pub, _desc(_ex(i, j)["visit"], rr78=STOP, rule=rule, cand=_candidate(rule, pub), cells=cells or hz)


# ------------------------------------------------------------------------------------------------ the reference
class _Unsupported(Exception):
    """The reference met an unsupported condition (its reason is args[0])."""


_TARGET_FIELDS = ("card_indices", "target_indices")


def _norm(a) -> tuple:
    f = dataclasses.asdict(a)
    return type(a).__name__, tuple(sorted((k, tuple(v or ()) if k in _TARGET_FIELDS else
                                           (tuple(v) if isinstance(v, list) else v)) for k, v in f.items()))


def _act(step: dict):
    cls = getattr(A, step["action"])
    return cls(**{k: (tuple(v) if isinstance(v, list) else v) for k, v in step["fields"].items()})


def _matches(got, want) -> bool:
    return _norm(got) == _norm(want)


def _face_down(d: dict) -> bool:
    return any(c.get("facing") == "back" for a in ("hand", "jokers") for c in d["areas"][a])


def _ref_hand(g, draw_seed: str, t: int):
    """P32's hand decision (plan 6.3, A4 items 2 and 6): with a face-down card in the hand or on the board, the
    shortest legal play tuple, lexicographically smallest; else Round 24's preview-best-play on the preview copy."""
    d = g.to_dict()
    if _face_down(d):
        n = len(d["areas"]["hand"])
        for size in range(1, 6):
            for tup in itertools.combinations(range(n), size):
                if g.check(A.PlayHand(card_indices=tup)) is None:
                    return A.PlayHand(card_indices=tup)
        raise _Unsupported("no legal play")
    e = copy.deepcopy(d)
    e["areas"]["deck"] = pm.preview_deck(d["areas"]["deck"], draw_seed, t)
    try:
        kind, idx = r24.policy_step(None, e, f"{draw_seed}/P{t}")
    except Exception as ex:  # noqa: BLE001
        raise _Unsupported("unreconstructable preview") from ex
    a = A.PlayHand(card_indices=tuple(idx)) if kind == "play" else A.Discard(card_indices=tuple(idx))
    if g.check(a) is not None:                     # A4 item 6: action legality not reconstructable on the live arm
        raise _Unsupported("unreconstructable preview")
    return a


def _state_of(d: dict) -> dict:
    return {"areas/deck": d["areas"]["deck"], "areas/hand": d["areas"]["hand"], "areas/discard": d["areas"]["discard"],
            "hands": d["hands"]}


def _ref_ut(g, area: str, e: int):
    """U_T (plan 4.2, A1) through `round32_rules.resolve` on facts read from the bare game: the engine's target counts,
    the visible hand positions, the forced card. Returns a `round32_rules.Tuple_`."""
    d = g.to_dict()
    lo, hi, needs = g._g.consumable_target_info(area, e)          # noqa: SLF001
    hand = d["areas"]["hand"]
    row = {"targeting": {area: [{"i": e, "key": d["areas"][area][e]["center"], "min": int(lo), "max": int(hi),
                                 "needs": bool(needs)}],
                         "card_mask": "".join("0" if c.get("facing") == "back" else "1" for c in hand),
                         "forced_card": next((i for i, c in enumerate(hand)
                                              if (c.get("ability") or {}).get("forced_selection")), None)},
           "pack": {"dealt_hand": [rc.card_brief(c) for c in hand]}}
    return rules.resolve(d["areas"][area][e]["center"], row, area, e, rules.context(_state_of(d)))


def _ref_ut_tuple(g, area: str, e: int):
    u = _ref_ut(g, area, e)
    return tuple(u.cards) if u.status == "tuple" else (() if u.status == "untargeted" else None)


_PLANET_HAND = {v: k for k, v in rules.PLANET.items()}


def _ref_pick(g, rule: str):
    """The next pick of the candidate's pack selector (plan 4.3 K2, K5, K7, K9; 4.2 ties) on the pack's current public
    state (A6 22: K7's fit recomputed after each pick). A U_T fact that is unknown ahead of the chosen card, or with no
    chosen card, is unsupported (A6 22, as `round32_rules`' pack evaluation)."""
    d = g.to_dict()
    cont, st = d["areas"]["pack_cards"], _state_of(d)
    ctx = rules.context(st)

    def legal(e, t=()):
        a = A.PickPackCard(card_index=e, target_indices=tuple(t))
        return a if g.check(a) is None else None
    if rule == "K2":
        tstar = rules.t_star({"hands": d["hands"]})
        order = sorted(((e, c) for e, c in enumerate(cont) if c["center"] in _PLANET_HAND),
                       key=lambda ec: (_PLANET_HAND[ec[1]["center"]] != tstar,
                                       -int(d["hands"][_PLANET_HAND[ec[1]["center"]]]["level"]),
                                       rules.HAND_ORDER.index(_PLANET_HAND[ec[1]["center"]]), ec[0]))
        for e, _ in order:
            if a := legal(e):
                return a
    elif rule == "K5":
        unknown = False
        for e, c in enumerate(cont):
            if c["center"] in rules.L_T:
                u = _ref_ut(g, "pack_cards", e)
                unknown = unknown or u.status == "unknown"
                if u.status == "tuple" and (a := legal(e, u.cards)):
                    if unknown:
                        raise _Unsupported("unknown targeting")
                    return a
        if unknown:
            raise _Unsupported("unknown targeting")
    elif rule == "K7":
        for e, c in enumerate(cont):
            b = rc.card_brief(c)
            special = b["key"] not in (None, "", "c_base") or b.get("seal") or b.get("edition")
            if special and b.get("rank") is not None and rules.fits_brief(b, st, ctx) and (a := legal(e)):
                return a
    elif rule == "K9":
        unknown = False
        for key in rules.L_S:
            for e, c in enumerate(cont):
                if c["center"] == key:
                    u = _ref_ut(g, "pack_cards", e)
                    unknown = unknown or u.status == "unknown"
                    if u.status in ("tuple", "untargeted") and (a := legal(e, u.cards)):
                        if unknown:
                            raise _Unsupported("unknown targeting")
                        return a
        if unknown:
            raise _Unsupported("unknown targeting")
    else:
        raise KeyError(rule)
    return A.SkipPack()


def _ref_s32(g):
    """S32's buy loop (plan 6.3): while a joker slot is free, the first joker on the shelf in displayed order with
    cost <= cash; nothing else. Acquiring Fortune Teller or Satellite is unsupported (A3 item 2)."""
    while True:
        d = g.to_dict()
        if len(d["areas"]["jokers"]) >= int(d["game"]["joker_slots"]):
            return
        k = next((k for k, c in enumerate(d["areas"]["shop_jokers"]) if str(c["center"]).startswith("j_")
                  and int(c["costs"]["cost"]) <= int(d["game"]["dollars"])), None)
        if k is None:
            return
        key = d["areas"]["shop_jokers"][k]["center"]
        yield A.BuyCard(shop_index=k)
        if key in PRIVATE:
            raise _Unsupported("private history")


def _drive(gen, g) -> list:
    """Steps every action a reference generator yields on `g` and returns them."""
    out = []
    for a in gen:
        g.step(a)
        out.append(a)
    return out


def _ref_ao(g):
    for a in rb.ao_apply(g.clone()):
        yield a


def _ref_rr78(g, bank, draw, visit, rerolls, recorded, arm, ctx):
    """One RR78 firing (plan 6.2): the recorded decision under the hard guards, else the adapter; a guard refusal in
    the control (and the null treatment, A6 16) is unsupported, in a rule's treatment the adapter runs from the same
    count (A6 6: a refused recorded RR78 decision)."""
    f = rb.fire(g.clone(), _surrogate(bank, draw), visit, rerolls, recorded)
    if f.refusal is not None and f.refusal != rb.PRIVATE_HISTORY:
        if ctx["ctl"]:
            raise _Unsupported(f"control refusal: {f.refusal}")
        ctx["refused_rr78"] = True
        f = rb.fire(g.clone(), _surrogate(bank, draw), visit, rerolls, None)
    for x in f.actions:
        yield x["action"]
    if f.refusal == rb.PRIVATE_HISTORY:
        raise _Unsupported("private history")


def _in_scope(d: dict) -> bool:
    o, _ = rc.next_blind_of(d)
    return o is not None and 4 <= (o - 1) // 3 + 1 <= 8


def _ref_exit(g, bank, draw, visit, rerolls, recorded, arm, ctx, rr78: bool = True):
    """The exit sequence: RR78 if the next blind is in Antes 4-8, AO v1, NextRound."""
    if rr78 and _in_scope(g.to_dict()):
        yield from _ref_rr78(g, bank, draw, visit, rerolls, recorded, arm, ctx)
    yield from _ref_ao(g)
    ctx["exit_cash"] = int(g.to_dict()["game"]["dollars"])
    yield A.NextRound()


def _ref_candidate(g, desc: dict, ctx: dict):
    rule, cand = desc["rule"], desc["candidate"]
    a = pm.engine_action(cand, g.to_dict()["areas"], "candidate")
    if rule == "K1":                                   # A6 5: BuyAndUse when the engine accepts it
        both = A.BuyAndUse(shop_index=a.shop_index, target_indices=())
        if g.check(both) is None:
            yield both
        else:
            yield A.BuyCard(shop_index=a.shop_index)
            i = next(i for i, c in enumerate(g.to_dict()["areas"]["consumables"])
                     if int(c["sort_id"]) == cand["entity_sid"])
            yield A.UseConsumable(card_index=i, target_indices=())
    elif rule == "K4":
        yield a
        ctx["k4"] = cand["entity_sid"]
    elif rule == "K11":
        yield a
    elif rule in ("K2", "K5", "K7", "K9"):
        yield a
        while g.to_dict()["phase"] == "pack_opening":
            yield _ref_pick(g, rule)
    else:
        raise KeyError(rule)


def _debit(g, a) -> int:
    """A6 19: the cash an action takes in the current state: the rebound offer's current price, or the current reroll
    cost with a free reroll as no debit; 0 for an action with no debit."""
    d = g.to_dict()
    if isinstance(a, (A.BuyCard, A.BuyAndUse)):
        return int(d["areas"]["shop_jokers"][a.shop_index]["costs"]["cost"])
    if isinstance(a, A.OpenBooster):
        return int(d["areas"]["shop_booster"][a.card_index]["costs"]["cost"])
    if isinstance(a, A.RedeemVoucher):
        return int(d["areas"]["shop_vouchers"][a.card_index]["costs"]["cost"])
    if isinstance(a, A.Reroll):
        return 0 if int(d["current_round"]["free_rerolls"]) > 0 else int(d["current_round"]["reroll_cost"])
    return 0


def _ref_qualifying(g, desc: dict, bank: str, draw: int, arm: str, ctx: dict):
    kind, fa, r = desc["kind"], desc["first_action"], desc["rr78"]
    visit, rule = desc["visit"], desc["rule"]
    rec = None if r is None else {k: r[k] for k in ("next", "sell_sid", "buy_sid")}
    rerolls = 0 if r is None else r["rerolls"]
    if arm == "treatment" and rule == "K12":
        yield from _ref_exit(g, bank, draw, visit, 0, None, arm, ctx)
        return
    if arm == "treatment" and desc["candidate"] is not None:
        yield from _ref_candidate(g, desc, ctx)
    if kind == "c":
        yield from _ref_exit(g, bank, draw, visit, 0, None, arm, ctx, rr78=False)
        return
    if fa["type"] == "NextRound":
        yield from _ref_exit(g, bank, draw, visit, rerolls, rec, arm, ctx)
        return
    try:
        a = pm.engine_action(fa, g.to_dict()["areas"], "first_action")
        legal = g.check(a) is None
    except pm.Malformed:
        a, legal = None, False
    if legal and not ctx["ctl"]:                       # A6 19: a non-null treatment also needs debit <= cash
        debit = _debit(g, a)
        legal = debit <= int(g.to_dict()["game"]["dollars"])
    if legal:
        yield a
    elif ctx["ctl"]:
        raise _Unsupported("control refusal: first action")
    else:
        ctx["refused_first"] = True
    if g.to_dict()["phase"] == "pack_opening":
        yield A.SkipPack()
    yield from _ref_s32(g)
    yield from _ref_exit(g, bank, draw, visit, 0, None, arm, ctx)


def _ref_p32(g, public: dict, bank: str, draw: int, arm: str, ctx: dict):
    seed, hz = _seed(bank, draw), _horizon(public)
    exact, t, first_blind = pm.post_boss(public), 0, True
    while True:
        d = g.to_dict()
        ph = d["phase"]
        if ph == "game_over":
            return
        if ph == "blind_select":
            _, c = rc.next_blind_of(d)
            cell = c.replace("_", "-")
            k = len(ctx["entered"])
            if k >= len(hz) or cell != hz[k]:            # A6 21: each entry is the horizon's next cell
                raise _Unsupported("blind progression")
            ctx["entered"].append(cell)
            ctx["blind"], ctx["target"] = cell, None
            yield A.SelectBlind()
            b = g.to_dict()["blind"]                     # A6 11: the active blind after SelectBlind
            if b.get("key") == "bl_ox" and not b.get("disabled") and not exact:
                raise _Unsupported("private history")
        elif ph == "selecting_hand":
            if ctx["target"] is None:
                ctx["target"] = float(d["blind"]["chips"])
            if arm == "treatment" and ctx.get("k4") is not None and first_blind:
                first_blind = False
                i = next((i for i, c in enumerate(d["areas"]["consumables"]) if int(c["sort_id"]) == ctx["k4"]), None)
                u = None if i is None else _ref_ut(g, "consumables", i)
                if u is not None and u.status == "unknown":     # A6 22
                    raise _Unsupported("unknown targeting")
                if u is not None and u.status in ("tuple", "untargeted"):
                    yield A.UseConsumable(card_index=i, target_indices=tuple(u.cards))
                    continue
            first_blind = False
            ctx["face_down"] = ctx.get("face_down", False) or _face_down(d)
            yield _ref_hand(g, seed, t)
            t += 1
            ctx["t"] = t
        elif ph == "round_eval":
            cell = ctx["blind"]
            ctx["cleared"].append(cell)
            if float(d["game"]["chips"]) < ctx["target"]:
                ctx["saves"].append(cell)
            exact = exact or cell.endswith("Boss")
            if cell == hz[-1]:
                return
            yield A.CashOut()
        elif ph == "shop":
            yield from _ref_s32(g)
            yield from _ref_ao(g)
            yield A.NextRound()
        elif ph == "pack_opening":
            yield A.SkipPack()
        else:
            raise _Unsupported(f"phase {ph}")


def _ctx(desc: dict, arm: str) -> dict:
    return {"cleared": [], "saves": [], "exit_cash": None, "refused_rr78": False, "refused_first": False,
            "face_down": False, "t": 0, "entered": [], "ctl": arm == "control" or desc["rule"] is None}


def _ref_arm(g, public, desc, bank, draw, arm, ctx):
    yield from _ref_qualifying(g, desc, bank, draw, arm, ctx)
    yield from _ref_p32(g, public, bank, draw, arm, ctx)


def _replay(public: dict, desc: dict, bank: str, draw: int, arm: str, trace) -> dict:
    """Replays one arm's trace against the reference from the test's own rebuild. Returns {"problems", "start_hash",
    "unsupported", "complete", "cleared", "saves", "exit_cash", "refused", "face_down", "t"}."""
    built = _rebuild(public, desc, bank, draw)
    g = built.game
    ctx = _ctx(desc, arm)
    out = {"problems": [], "start_hash": g.state_hash(), "unsupported": None, "complete": False}
    gen = _ref_arm(g, public, built.descriptor, bank, draw, arm, ctx)
    if not isinstance(trace, list):
        out["problems"].append(f"{arm}: trace is {type(trace).__name__}, not a list")
        return {**out, **ctx}
    try:
        want = next(gen)
    except StopIteration:
        want = None
    except _Unsupported as e:
        want, out["unsupported"] = None, str(e.args[0])
    for i, st in enumerate(trace):
        try:
            got = _act(st)
        except Exception as e:  # noqa: BLE001
            out["problems"].append(f"{arm} step {i}: not an engine action record ({e!r:.80})")
            break
        if want is None:
            out["problems"].append(f"{arm} step {i}: {got!r} after the reference ended "
                                   f"({out['unsupported'] or 'end of the draw'})")
            break
        if not _matches(got, want):
            out["problems"].append(f"{arm} step {i}: trace {got!r}, reference {want!r}")
            break
        g.step(got)
        if g.state_hash() != st.get("hash"):
            out["problems"].append(f"{arm} step {i}: post-step hash differs from the replay's")
            break
        try:
            want = gen.send(got)
        except StopIteration:
            want = None
        except _Unsupported as e:
            want, out["unsupported"] = None, str(e.args[0])
    out["complete"] = want is None and not out["problems"]
    out["next"] = want
    return {**out, **ctx}


def _ref_run(public: dict, desc: dict, bank: str, draw: int, arm: str) -> dict:
    """The reference played forward (test construction only): {"trace", "unsupported", "cleared", "saves", ...}."""
    built = _rebuild(public, desc, bank, draw)
    g = built.game
    ctx = {**_ctx(desc, arm), "unsupported": None, "trace": []}
    gen = _ref_arm(g, public, built.descriptor, bank, draw, arm, ctx)
    try:
        want = next(gen)
        while True:
            a = want
            g.step(a)
            ctx["trace"].append({"action": type(a).__name__, "fields": dataclasses.asdict(a), "hash": g.state_hash()})
            want = gen.send(a)
    except StopIteration:
        pass
    except _Unsupported as e:
        ctx["unsupported"] = str(e.args[0])
    return ctx


# ------------------------------------------------------------------------------------------------ checking a pair
ARM_KEYS = ("start_hash", "trace", "results", "exit_cash", "flags", "hand_decisions")
FLAG_KEYS = ("refused_recorded", "refused_rr78", "refused_first_action", "face_down", "bones_save")


def _shape(pair, desc: dict) -> list[str]:
    if not isinstance(pair, dict):
        return [f"play_pair returned {type(pair).__name__}, not a dict"]
    bad = [f"result lacks {k!r}" for k in ("token", "status", "reason", "cash_diff", "control", "treatment")
           if k not in pair]
    if bad:
        return bad
    if pair["token"] != desc["token"]:
        bad.append(f"token {pair['token']!r} is not the descriptor's {desc['token']!r}")
    if pair["status"] not in ("ok", "unsupported"):
        bad.append(f"status {pair['status']!r}")
    for arm in ("control", "treatment"):
        a = pair[arm]
        if not isinstance(a, dict) or [k for k in ARM_KEYS if k not in a]:
            bad.append(f"{arm}: lacks {[k for k in ARM_KEYS if not isinstance(a, dict) or k not in a]}")
            continue
        if not isinstance(a["flags"], dict) or sorted(a["flags"]) != sorted(FLAG_KEYS):
            bad.append(f"{arm}: flags {a['flags']!r} are not exactly {FLAG_KEYS}")
        if not isinstance(a["results"], dict) or sorted(a["results"]) != sorted(desc["cells"]):
            bad.append(f"{arm}: result cells {sorted(a['results']) if isinstance(a['results'], dict) else a['results']}"
                       f" are not the requested {sorted(desc['cells'])}")
            continue
        for cell, r in a["results"].items():
            if not isinstance(r, dict) or r.get("outcome") not in (*OUTCOMES, "unsupported") or "save" not in r \
                    or "reason" not in r:
                bad.append(f"{arm} {cell}: result {r!r} is not {{outcome, reason, save}}")
    try:
        json.dumps(pair)
    except (TypeError, ValueError) as e:
        bad.append(f"result is not JSON-able ({e})")
    return bad


def _no_score(pair: dict) -> list[str]:
    return [f"{arm} {cell}: {r.get('outcome')!r} on an unsupported pair" for arm in ("control", "treatment")
            for cell, r in (pair[arm].get("results") or {}).items() if r.get("outcome") != "unsupported"]


_CHECKS: dict = {}


def _check_pair(public: dict, desc: dict, bank: str, draw: int, pair) -> list[str]:
    """Every difference between `pair` and the reference replay of both arms (module docstring); memoized on the
    exact inputs and result."""
    try:
        key = (rc.canon(public), rc.canon(desc), bank, int(draw), json.dumps(pair, sort_keys=True, default=repr))
    except Exception:  # noqa: BLE001
        return _check_pair_now(public, desc, bank, draw, pair)
    if key not in _CHECKS:
        _CHECKS[key] = _check_pair_now(public, desc, bank, draw, pair)
    return list(_CHECKS[key])


def _check_pair_now(public: dict, desc: dict, bank: str, draw: int, pair) -> list[str]:
    bad = _shape(pair, desc)
    if bad:
        return bad
    tag = f"{bank}:{draw}"
    try:
        built = _rebuild(public, desc, bank, draw)
    except (pm.Unsupported, pm.Unscorable) as e:
        why = str(e.args[0]) if e.args else ""
        if pair["status"] != "unsupported" or pair["reason"] != why:
            bad.append(f"{tag}: the map refuses the anchor ({why!r}) but the pair is {pair['status']} "
                       f"({pair['reason']!r})")
        return bad + _no_score(pair)
    reps = {arm: _replay(public, desc, bank, draw, arm, pair[arm]["trace"]) for arm in ("control", "treatment")}
    for arm, r in reps.items():
        bad += [f"{tag} {p}" for p in r["problems"]]
        if pair[arm]["start_hash"] != built.game.state_hash():
            bad.append(f"{tag} {arm}: start_hash is not the rebuilt state's (deck, targets and run seed are shared)")
    reasons = [r["unsupported"] for r in reps.values() if r["unsupported"]]
    if pair["status"] == "unsupported":
        if not reasons:
            bad.append(f"{tag}: pair unsupported ({pair['reason']!r}) where the reference plays both arms through")
        elif not any(pair["reason"] == x or (x.startswith("control refusal") and
                                             str(pair["reason"]).startswith("control refusal")) for x in reasons):
            bad.append(f"{tag}: reason {pair['reason']!r}, reference {reasons}")
        return bad + _no_score(pair)
    if reasons:
        return bad + [f"{tag}: the reference meets {reasons} but the pair is ok"]
    for arm, r in reps.items():
        if not r["complete"]:
            bad.append(f"{tag} {arm}: the trace stops before the end of the draw (reference next {r['next']!r})")
    if bad:
        return bad
    hz = _horizon(public)
    for arm, r in reps.items():
        a = pair[arm]
        for cell in desc["cells"]:
            want = ("unsupported", "outside horizon") if cell not in hz else \
                (("cleared" if cell in r["cleared"] else "not_cleared"), None)
            got = a["results"][cell]
            if (got["outcome"], got["reason"]) != want or bool(got["save"]) != (cell in r["saves"]):
                bad.append(f"{tag} {arm} {cell}: {got}, replay gives outcome {want[0]!r} reason {want[1]!r} "
                           f"save {cell in r['saves']}")
        want_flags = {"refused_recorded": bool(r["refused_rr78"] or r["refused_first"]),
                      "refused_rr78": bool(r["refused_rr78"]), "refused_first_action": bool(r["refused_first"]),
                      "face_down": bool(r["face_down"]), "bones_save": bool(r["saves"])}
        if {k: bool(v) for k, v in a["flags"].items()} != want_flags:
            bad.append(f"{tag} {arm}: flags {a['flags']}, replay gives {want_flags}")
        if a["exit_cash"] != r["exit_cash"]:
            bad.append(f"{tag} {arm}: exit_cash {a['exit_cash']}, replay gives {r['exit_cash']}")
        if a["hand_decisions"] != r["t"]:
            bad.append(f"{tag} {arm}: hand_decisions {a['hand_decisions']}, replay counts {r['t']}")
    want_diff = reps["treatment"]["exit_cash"] - reps["control"]["exit_cash"]
    if pair["cash_diff"] != want_diff:
        bad.append(f"{tag}: cash_diff {pair['cash_diff']}, replay gives {want_diff}")
    return bad


_PAIRS: dict = {}


def _play(m, public: dict, desc: dict, bank: str, draw: int):
    """play_pair on copies of its inputs; a pair already played in this session is reused (Q1 tests determinism with
    direct calls), so tests that share anchor families do not replay them."""
    key = (id(m), rc.canon(public), rc.canon(desc), bank, int(draw))
    if key not in _PAIRS:
        _PAIRS[key] = m.play_pair(copy.deepcopy(public), copy.deepcopy(desc), bank, draw)
    return copy.deepcopy(_PAIRS[key])


def _run_cases(prop: str, m, cases: list, draws=DRAWS) -> tuple[list, int, dict]:
    """Plays and checks every (name, public, descriptor) at every draw; returns (problems, pairs, results)."""
    bad, out = [], {}
    for name, pub, desc in cases:
        for bank, draw in draws:
            try:
                pair = _play(m, pub, desc, bank, draw)
            except Exception as e:  # noqa: BLE001
                bad.append(f"{name} {bank}:{draw}: play_pair raised {type(e).__name__}: {e!s:.160}")
                continue
            out[(name, bank, draw)] = pair
            bad += [f"{name} {p}" for p in _check_pair(pub, desc, bank, draw, pair)]
    return bad, len(cases) * len(draws), out


# ------------------------------------------------------------------------------------------------ anchor families
def _kind_cases() -> list:
    """(name, public, descriptor) for every anchor kind and first-action family, null rule (Round 24 exits moved to
    the shop before the Ante 7 Big blind, the roster's late window): exit kind (a) with a recorded stop, a recorded
    reroll and a recorded trade; kind (b) at reroll counts 1 and 2; kind (c); non-exit kind (a) BuyCard of a joker
    into a free slot, Reroll, SellCard of a consumable, OpenBooster (the baseline-opened pack closed with SkipPack),
    SwapJokersLeft, and a Reroll the engine allows into Credit Card debt (A6 16, 19: the null treatment takes it as
    the control does)."""
    out = []
    i, j = _find_full_board()
    pub = _late(_pub(i, j, 60), "Big", 7)
    v = _ex(i, j)["visit"]
    hz = _horizon(pub)
    out.append(("exit stop", pub, _desc(v, rr78=STOP, cells=hz)))
    out.append(("exit reroll", pub, _desc(v, rr78={**STOP, "next": "reroll"}, cells=hz)))
    trade = _find_trade()
    if trade:
        tp, tv, sell, buy = trade
        out.append(("exit trade", tp, _desc(tv, rr78={"rerolls": 0, "next": "trade", "sell_sid": sell, "buy_sid": buy},
                                           cells=_horizon(tp))))
    for k in (1, 2):
        out.append((f"kind b at {k}", pub, _desc(v, kind="b", rr78={**STOP, "rerolls": k, "next": "reroll"}, cells=hz)))
    out.append(("kind c", pub, _desc(v, kind="c", cells=hz)))
    fi, fj = _find_free_slot_joker()
    fp = _late(_pub(fi, fj, 60), "Big", 7)
    joker = next(c for c in fp["areas/shop_jokers"] if c["center"].startswith("j_") and c["center"] not in PRIVATE)
    out.append(("non-exit BuyCard joker", fp, _desc(_ex(fi, fj)["visit"], first=_action("BuyCard", joker["sort_id"]),
                                                  cells=_horizon(fp))))
    out.append(("non-exit Reroll", pub, _desc(v, first=_action("Reroll"), cells=hz)))
    ci, cj = _find_consumable()
    cp = _late(_pub(ci, cj, 60), "Big", 7)
    out.append(("non-exit SellCard consumable", cp,
                _desc(_ex(ci, cj)["visit"], first=_action("SellCard", cp["areas/consumables"][0]["sort_id"]),
                      cells=_horizon(cp))))
    pack = next(c for c in pub["areas/shop_booster"])
    out.append(("non-exit OpenBooster", pub, _desc(v, first=_action("OpenBooster", pack["sort_id"]), cells=hz)))
    out.append(("non-exit SwapJokersLeft", pub,
                _desc(v, first=_action("SwapJokersLeft", pub["areas/jokers"][1]["sort_id"]), cells=hz)))
    out.append(("non-exit Reroll into Credit Card debt", *_credit_case(3)))
    return out


@functools.lru_cache(maxsize=None)
def _find_full_board(files: int = 60) -> tuple[int, int]:
    """A development exit with a full board, a booster on the shelf, no private joker on board or shelf."""
    for i in range(min(files, len(_dev_paths()))):
        for j, ex in enumerate(_dev_doc(i)["exits"]):
            p = rc.split(ex["snapshot"])[0]
            if _plain(p) and len(p["areas/jokers"]) >= 5 and p["areas/shop_booster"] and \
                    not {c["center"] for c in p["areas/shop_jokers"]} & set(PRIVATE):
                return i, j
    raise AssertionError("test construction: no full-board development exit")


@functools.lru_cache(maxsize=None)
def _find_free_slot_joker(files: int = 120) -> tuple[int, int]:
    for i in range(min(files, len(_dev_paths()))):
        for j, ex in enumerate(_dev_doc(i)["exits"]):
            p = rc.split(ex["snapshot"])[0]
            jk = [c for c in p["areas/shop_jokers"] if c["center"].startswith("j_") and c["center"] not in PRIVATE]
            if _plain(p) and len(p["areas/jokers"]) < 5 and jk and int(jk[0]["costs"]["cost"]) <= 60:
                return i, j
    raise AssertionError("test construction: no development exit with a free joker slot and a joker on the shelf")


@functools.lru_cache(maxsize=None)
def _find_consumable(files: int = 120) -> tuple[int, int]:
    for i in range(min(files, len(_dev_paths()))):
        for j, ex in enumerate(_dev_doc(i)["exits"]):
            p = rc.split(ex["snapshot"])[0]
            if _plain(p) and p["areas/consumables"] and p["areas/consumables"][0]["center"] != "c_fool":
                return i, j
    raise AssertionError("test construction: no development exit holding a consumable")


@functools.lru_cache(maxsize=None)
def _find_trade(files: int = 60):
    """(public, visit, sell_sid, buy_sid) of a development exit where R's evaluation at the surrogate of A:0 trades
    (a recorded trade the control's guards accept)."""
    tries = 0
    for i in range(min(files, len(_dev_paths()))):
        for j, ex in enumerate(_dev_doc(i)["exits"]):
            p = _pub(i, j, 60)
            if not _plain(p) or len(p["areas/jokers"]) < 5 or tries >= 40:
                continue
            tries += 1
            g = _rebuild(p, _desc(ex["visit"], rr78=STOP), "A", 0).game
            f = rb.fire(g, _surrogate("A", 0), ex["visit"])
            if f.refusal is None and f.evals and f.evals[0]["next"] == "trade":
                ids = {v: k for k, v in _rebuild(p, _desc(ex["visit"], rr78=STOP), "A", 0).ids.items()}
                sell, buy = f.evals[0]["chosen"]
                return p, ex["visit"], ids[sell], ids[buy]
    return None


def _credit_case(dollars: int, free: int = 0, rule: str | None = None) -> tuple:
    """(public, descriptor): development exit 85/2 (Credit Card held, so the engine spends down to -$20), moved to the
    shop before the Ante 7 Big blind, a Tarot of L_T at $3 added to the shelf, `free` free rerolls; the recorded first
    decision is a Reroll ($5 unless free). `rule` "K4" makes the Tarot the candidate; None is the null rule."""
    pub = _late(_pub(85, 2, dollars), "Big", 7)
    assert "j_credit_card" in {c["center"] for c in pub["areas/jokers"]}, "test construction: 85/2 lost Credit Card"
    pub["areas/shop_jokers"] = pub["areas/shop_jokers"] + [_shelf_card("c_magician", 990020, 3)]
    pub["current_round/free_rerolls"] = free
    cand = _candidate("K4", pub) if rule else None
    assert rule is None or (cand or {}).get("entity_sid") == 990020, "test construction: K4 does not select the Tarot"
    return pub, _desc(_ex(85, 2)["visit"], first=_action("Reroll"), rule=rule, cand=cand, cells=_horizon(pub))


# ------------------------------------------------------------------------------------------------ Q1
def test_q1_null_rule_arms_are_identical_at_every_anchor_kind():
    """Q1: with the null rule (rule and candidate None) the two arms are the same route, so at every anchor kind and
    first-action family (`_kind_cases`) and two draws their traces, results, exit cash and counters are identical,
    both replay against the reference from one rebuild, and cash_diff is 0."""
    m = _need("Q1", "round32_p2_arms", "play_pair")
    _need_dev()
    cases = _kind_cases()
    assert len(cases) >= 10, f"Q1 test construction: only {len(cases)} anchor families"
    bad, n, out = _run_cases("Q1", m, cases, draws=(("A", 0), ("B", 0)))
    for (name, bank, draw), pair in out.items():
        if not isinstance(pair, dict) or "control" not in pair:
            continue
        c, t = pair["control"], pair["treatment"]
        for k in ("start_hash", "trace", "results", "exit_cash", "hand_decisions"):
            if c.get(k) != t.get(k):
                bad.append(f"{name} {bank}:{draw}: the null rule's arms differ in {k}")
        if pair.get("status") == "ok" and pair.get("cash_diff") != 0:
            bad.append(f"{name} {bank}:{draw}: null rule cash_diff {pair.get('cash_diff')}")
    _fail("Q1", bad, n, "null-rule pairs that are not two identical reference arms")


def test_q1_every_roster_rule_shares_the_draw_between_arms():
    """Q1: for every roster rule at two Round 24 anchors, both arms start from the test's rebuild of the same draw
    (one start_hash: deck order, per-round targets, run seed), and each arm replays against the reference (control:
    the recorded route; treatment: the rule's action, then the recorded route)."""
    m = _need("Q1", "round32_p2_arms", "play_pair")
    _need_dev()
    cases = [(f"{r} anchor {k}", *_rule_case(r, k)) for r in ROSTER for k in (0, 1)]
    bad, n, _ = _run_cases("Q1", m, cases, draws=(("A", 0),))
    _fail("Q1", bad, n, "roster-rule pairs whose arms do not share the draw or do not replay")


def test_q1_same_draw_same_result_different_draws_differ():
    """Q1: the same bank and draw give byte-identical results (also in a second process with another
    PYTHONHASHSEED); A:0, A:1, A:2, B:0 give pairwise different start states."""
    m = _need("Q1", "round32_p2_arms", "play_pair")
    _need_dev()
    pub, desc = _rule_case("K2", 0)
    first = json.dumps(m.play_pair(copy.deepcopy(pub), copy.deepcopy(desc), "A", 0), sort_keys=True)
    assert json.dumps(m.play_pair(copy.deepcopy(pub), copy.deepcopy(desc), "A", 0), sort_keys=True) == first, \
        "Q1: two calls with the same bank and draw gave different results"
    child = ("import json, sys; sys.path.insert(0, sys.argv[1]); import round32_p2_arms as m; "
             "a = json.load(open(sys.argv[2])); print(json.dumps(m.play_pair(a['p'], a['d'], 'A', 0), sort_keys=True))")
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump({"p": pub, "d": desc}, f)
    try:
        r = subprocess.run([sys.executable, "-c", child, str(ROOT / "scripts"), f.name], capture_output=True, text=True,
                           timeout=600, env={**os.environ, "PYTHONHASHSEED": "4242"})
    finally:
        os.unlink(f.name)
    assert r.returncode == 0, f"Q1: play_pair failed in a child process: {r.stderr[-400:]}"
    assert r.stdout.strip().splitlines()[-1] == first, "Q1: the result differs in a process with PYTHONHASHSEED=4242"
    starts = {}
    for bank, draw in (("A", 0), ("A", 1), ("A", 2), ("B", 0)):
        pair = m.play_pair(copy.deepcopy(pub), copy.deepcopy(desc), bank, draw)
        starts[(bank, draw)] = pair["control"]["start_hash"]
    assert len(set(starts.values())) == 4, f"Q1: different draws share a start state: {starts}"


# ------------------------------------------------------------------------------------------------ Q3
def _hand_states() -> list:
    """(name, game, draw seed, t): the first hand decision of the next blind after several development anchors, a later
    decision of the same blind, and face-down decisions (The House, The Mark, The Wheel, Amber Acorn at the Ante 8
    Boss, on a synthetic late anchor)."""
    out = []
    for (i, j) in [(1, 0), (2, 0), (5, 1), (9, 0), (14, 0)]:
        pub = _pub(i, j)
        if not _plain(pub):
            continue
        g = _rebuild(pub, _desc(_ex(i, j)["visit"]), "A", 0).game
        g.step(A.NextRound())
        g.step(A.SelectBlind())
        out.append((f"dev {i}/{j} t=0", g, "round32-p2-A:0", 0))
        g2 = g.clone()
        g2.step(_ref_hand(g2, "round32-p2-A:0", 0))
        if g2.to_dict()["phase"] == "selecting_hand":
            out.append((f"dev {i}/{j} t=1", g2, "round32-p2-A:0", 1))
    for boss in ("bl_house", "bl_mark", "bl_wheel", "bl_final_acorn"):
        pub = _late(_pub(1, 0), "Boss", 8, boss)
        for draw in range(4):
            g = _rebuild(pub, _desc(_ex(1, 0)["visit"]), "B", draw).game
            g.step(A.NextRound())
            g.step(A.SelectBlind())
            if _face_down(g.to_dict()):
                out.append((f"{boss} B:{draw}", g, f"round32-p2-B:{draw}", 0))
                break
    return out


def _variants(g) -> list:
    """The live game with its unseen order, RNG, or hidden identities changed, the public view fixed."""
    d = g.to_dict()
    out = []
    v = copy.deepcopy(d)
    v["areas"]["deck"] = list(reversed(v["areas"]["deck"]))
    out.append(("deck order reversed", v))
    v = copy.deepcopy(d)
    v["rng"] = rs.fresh_rng("other-live-seed")
    v["run"] = dict(v["run"], seed="other-live-seed")
    out.append(("live RNG replaced", v))
    v = copy.deepcopy(d)
    top = int(v["sim"]["next_sort_id"])
    for n, c in enumerate(v["areas"]["deck"]):
        c["sort_id"] = top + 1000 + (len(v["areas"]["deck"]) - n)
    v["sim"]["next_sort_id"] = top + 1000 + len(v["areas"]["deck"]) + 1
    out.append(("deck identities relabelled", v))
    v = copy.deepcopy(out[0][1])
    v["rng"], v["run"] = out[1][1]["rng"], out[1][1]["run"]
    for n, c in enumerate(v["areas"]["deck"]):
        c["sort_id"] = top + 5000 + n
    v["sim"]["next_sort_id"] = top + 5000 + len(v["areas"]["deck"]) + 1
    out.append(("all three", v))
    return out


def test_q3_hand_decision_is_the_preview_copy_policy_and_ignores_the_live_hidden_state():
    """Q3: at every hand state of `_hand_states`, `hand_decision` equals the reference (A4 item 2's face-down rule, else
    preview-best-play on A4 item 6's preview copy), leaves the game unchanged, and gives the same decision when the
    live arm's deck order, RNG or deck identities change with the public view fixed."""
    m = _need("Q3", "round32_p2_policy", "hand_decision")
    _need_dev()
    states = _hand_states()
    assert len(states) >= 10 and sum(_face_down(g.to_dict()) for _, g, _, _ in states) >= 3, \
        "Q3 test construction: too few hand states or face-down states"
    bad, n = [], 0
    for name, g, seed, t in states:
        want = _ref_hand(g.clone(), seed, t)
        h0 = g.state_hash()
        got = m.hand_decision(g, seed, t)
        n += 1
        if g.state_hash() != h0:
            bad.append(f"{name}: hand_decision changed the live game")
        if not _matches(got, want):
            bad.append(f"{name}: {got!r}, reference {want!r}")
        for vname, vd in _variants(g):
            try:
                vg = _game_of(vd)
            except Exception as e:  # noqa: BLE001
                raise AssertionError(f"Q3 test construction: variant {vname} does not load ({e})") from e
            n += 1
            if not _matches(m.hand_decision(vg, seed, t), want):
                bad.append(f"{name}, {vname}: the decision changed")
    _fail("Q3", bad, n, "hand decisions that differ from the reference or depend on the live hidden state")


def test_q3_preview_counter_counts_plays_and_discards_per_arm():
    """Q3: each arm's hand_decisions is its own count of PlayHand and Discard steps from zero over the whole draw, and
    the t-th decision used preview seed `<draw>/P<t>` (checked by the replay, which recomputes every decision with its
    own counter), on pairs where the treatment's K4 use or pack picks are not hand decisions."""
    m = _need("Q3", "round32_p2_arms", "play_pair")
    _need_dev()
    cases = [(f"{r} anchor 0", *_rule_case(r, 0)) for r in ("K4", "K5", "K2")]
    bad, n, out = _run_cases("Q3", m, cases)
    for key, pair in out.items():
        for arm in ("control", "treatment"):
            a = pair.get(arm) or {}
            count = sum(1 for s in a.get("trace") or [] if s.get("action") in ("PlayHand", "Discard"))
            if a.get("hand_decisions") != count:
                bad.append(f"{key} {arm}: hand_decisions {a.get('hand_decisions')}, trace has {count}")
    _fail("Q3", bad, n, "pairs whose preview counter is not the arm's own count")


# ------------------------------------------------------------------------------------------------ Q4
def _shop_game(pub: dict, visit: int, edit) -> Game:
    """A rebuilt shop state with `edit(dict)` applied to its snapshot (a synthetic shelf, board, cash or debt)."""
    d = _rebuild(pub, _desc(visit), "A", 0).game.to_dict()
    edit(d)
    return _game_of(d)


def _shelf_card(center: str, sid: int, cost: int) -> dict:
    c = copy.deepcopy(_CARDS()[center])
    c["sort_id"] = sid
    c.setdefault("costs", {})["cost"] = cost
    return c


def _s32_cases() -> list:
    """(name, game): synthetic shelves for S32's buy loop. Displayed order with a Planet, a Tarot and a booster first;
    an unaffordable joker before an affordable one; cost equal to cash (bought) and cash + 1 (not); two free slots and
    two jokers; no free slot; Credit Card debt (cost <= cash, not the engine's spendable); a voucher and a booster
    only."""
    i, j = _find_full_board()
    pub, v = _pub(i, j, 20), _ex(i, j)["visit"]
    jokers = [k for k in _CARDS() if k.startswith("j_") and k not in PRIVATE and k != "j_credit_card"][:4]
    planet = next(k for k in _CARDS() if k in _PLANET_HAND)
    tarot = next(k for k in _CARDS() if k in rules.L_T)
    out = []

    def shelf(spec, free: int = 1, dollars: int = 20, bankrupt=None):
        def edit(d):
            top = int(d["sim"]["next_sort_id"])
            d["areas"]["shop_jokers"] = [_shelf_card(c, top + n, cost) for n, (c, cost) in enumerate(spec)]
            d["sim"]["next_sort_id"] = top + len(spec) + 1
            d["areas"]["jokers"] = d["areas"]["jokers"][:int(d["game"]["joker_slots"]) - free]
            d["game"]["dollars"] = dollars
            if bankrupt is not None:
                d["game"]["bankrupt_at"] = bankrupt
        return _shop_game(pub, v, edit)
    out.append(("planet and tarot before a joker", shelf([(planet, 3), (tarot, 3), (jokers[0], 5)])))
    out.append(("unaffordable joker first", shelf([(jokers[0], 25), (jokers[1], 6)])))
    out.append(("cost equals cash", shelf([(jokers[0], 20)])))
    out.append(("cost is cash + 1", shelf([(jokers[0], 21)])))
    out.append(("two free slots, three jokers", shelf([(jokers[0], 4), (jokers[1], 5), (jokers[2], 6)], free=2)))
    out.append(("no free slot", shelf([(jokers[0], 4)], free=0)))
    out.append(("debt allowed by the engine, not by S32", shelf([(jokers[0], 10)], dollars=5, bankrupt=-20)))
    out.append(("second buy unaffordable after the first", shelf([(jokers[0], 12), (jokers[1], 9)], free=2)))
    out.append(("consumables only", shelf([(planet, 3), (tarot, 3)], free=2)))
    return out


def test_q4_s32_buys_only_the_first_affordable_joker_into_a_free_slot():
    """Q4: on every synthetic shelf of `_s32_cases`, `s32_buys` steps exactly the reference's buys (displayed order,
    cost <= cash, jokers only, while a slot is free) and nothing else: no reroll, pack, voucher, Planet or Tarot."""
    m = _need("Q4", "round32_p2_policy", "s32_buys")
    _need_dev()
    cases = _s32_cases()
    bad = []
    for name, g in cases:
        ref = g.clone()
        want = _drive(_ref_s32(ref), ref)
        live = g.clone()
        got = m.s32_buys(live)
        if [_norm(a) for a in got] != [_norm(a) for a in want]:
            bad.append(f"{name}: {got!r}, reference {want!r}")
        elif live.state_hash() != ref.state_hash():
            bad.append(f"{name}: the game after s32_buys is not the reference's")
    assert any(len(_drive(_ref_s32(c := g.clone()), c)) == 2 for _, g in cases), "Q4 test construction: no two-buy shelf"
    _fail("Q4", bad, len(cases), "shelves where S32 bought differently")


def _segments(trace: list) -> list[list[str]]:
    """The trace's action names cut after each NextRound: [qualifying visit, then one segment per later blind]."""
    out, cur = [], []
    for s in trace:
        cur.append(s["action"])
        if s["action"] == "NextRound":
            out.append(cur)
            cur = []
    return out + [cur]


def _shop_shape(names: list[str]) -> bool:
    """A later shop: CashOut, joker buys, AO swaps, NextRound (and SkipPack for a tag-opened pack)."""
    if "CashOut" not in names:
        return True
    tail = names[names.index("CashOut") + 1:]
    return all(a in ("BuyCard", "SwapJokersLeft", "NextRound", "SkipPack") for a in tail)


def test_q4_exit_sequence_at_every_anchor_kind():
    """Q4: at every anchor kind (`_kind_cases`, null rule) both arms replay against the reference's exit sequence
    (RR78 at most once in the qualifying visit, resuming a kind (b) firing at its count, AO v1, NextRound; S32 after a
    non-exit action; kind (c) without S32 or RR78; an explicit exit proposal without S32), and later shops hold only
    CashOut, joker buys, AO swaps and NextRound (no RR78)."""
    m = _need("Q4", "round32_p2_arms", "play_pair")
    _need_dev()
    cases = _kind_cases()
    bad, n, out = _run_cases("Q4", m, cases, draws=(("A", 0), ("B", 0)))
    for (name, bank, draw), pair in out.items():
        for arm in ("control", "treatment"):
            segs = _segments((pair.get(arm) or {}).get("trace") or [])
            q = segs[0]
            if name == "kind c" and any(a in ("Reroll", "SellCard", "BuyCard", "BuyAndUse") for a in q):
                bad.append(f"{name} {bank}:{draw} {arm}: kind (c) rerolled, sold or bought in the qualifying visit")
            if name.startswith("exit stop") and "BuyCard" in q:
                bad.append(f"{name} {bank}:{draw} {arm}: an exit proposal ran S32 or a purchase first")
            for s in segs[1:]:
                if not _shop_shape(s) or "Reroll" in s or "SellCard" in s:
                    bad.append(f"{name} {bank}:{draw} {arm}: a later shop is not S32 ({s})")
    _fail("Q4", bad, n, "pairs whose exit sequence or later shops differ from plan 6.2 and 6.3")


def test_q4_k12_treatment_enters_the_exit_sequence_without_s32():
    """Q4: K12's treatment takes no Reroll or purchase and no S32 in the qualifying visit (RR78, AO, NextRound only),
    while its control takes the recorded Reroll, then S32, then the exit sequence; with a free slot and an affordable
    joker the control's S32 buys and the treatment does not."""
    m = _need("Q4", "round32_p2_arms", "play_pair")
    _need_dev()
    cases = [(f"K12 anchor {k}", *_rule_case("K12", k)) for k in (0, 1)]
    fi, fj = _find_free_slot_joker()
    fp = _pub(fi, fj)
    joker = next(c for c in fp["areas/shop_jokers"] if c["center"].startswith("j_") and c["center"] not in PRIVATE)
    fp["game/dollars"] = 25 + int(joker["costs"]["cost"]) - 1           # the buy takes cash from 25+ to below 25
    cases.append(("K12 free slot", fp, _desc(_ex(fi, fj)["visit"], first=_action("BuyCard", joker["sort_id"]),
                                             rule="K12", cand=dict(NR), cells=_horizon(fp))))
    bad, n, out = _run_cases("Q4", m, cases)
    for (name, bank, draw), pair in out.items():
        c = _segments((pair.get("control") or {}).get("trace") or [])[0]
        t = _segments((pair.get("treatment") or {}).get("trace") or [])[0]
        if name == "K12 free slot" and pair.get("status") == "ok" and (c[:1] != ["BuyCard"] or t[:1] == ["BuyCard"]):
            bad.append(f"{name} {bank}:{draw}: control {c[:3]}, treatment {t[:3]} (the recorded buy is the "
                       "control's alone)")
    _fail("Q4", bad, n, "K12 pairs that differ from plan 6.2's K12 route")


# ------------------------------------------------------------------------------------------------ Q5
_FIRST = {"K1": (("BuyAndUse",), ("BuyCard", "UseConsumable")), "K2": (("OpenBooster",),), "K4": (("BuyCard",),),
          "K5": (("OpenBooster",),), "K7": (("OpenBooster",),), "K9": (("OpenBooster",),),
          "K11": (("RedeemVoucher",),)}


@pytest.mark.parametrize("rule", ROSTER)
def test_q5_treatment_executes_the_rule(rule):
    """Q5: at two Round 24 anchors of the rule and two draws, the treatment replays against the reference: the section
    4.3 action on the candidate's entity and its pick or use sequence (K1 use at once; K2, K5, K7, K9 picks by the
    frozen selector until the pack closes; K4 held and tried once on visible targets before the first play or discard
    of the next blind; K11 redeemed; K12 no recorded action and no S32), then the recorded first decision (A4 item 1
    on refusal), then the route of plan 6.2. The treatment's first steps are the rule's action."""
    m = _need("Q5", "round32_p2_arms", "play_pair")
    _need_dev()
    cases = [(f"{rule} anchor {k}", *_rule_case(rule, k)) for k in (0, 1)]
    bad, n, out = _run_cases("Q5", m, cases)
    for (name, bank, draw), pair in out.items():
        names = [s.get("action") for s in (pair.get("treatment") or {}).get("trace") or []]
        if rule in _FIRST and not any(tuple(names[:len(p)]) == p for p in _FIRST[rule]):
            bad.append(f"{name} {bank}:{draw}: treatment starts {names[:3]}, not {rule}'s {_FIRST[rule]}")
    _fail("Q5", bad, n, f"{rule} pairs whose treatment is not the section 4.3 sequence")


def test_q5_recorded_first_decision_needs_engine_legality_and_cash():
    """Q5 (A6 16, 19; A4 item 1): the recorded first decision is a $5 Reroll under Credit Card. At $3 the control
    rerolls into debt and the null treatment does the same (identical arms). K4's treatment buys its $3 Tarot first:
    at $4 the Reroll ($5 > $1 left) is refused although the engine would allow it, and the arm continues with
    refused_first_action set; with a free reroll, or at $9, it rerolls. Every pair replays against the reference."""
    m = _need("Q5", "round32_p2_arms", "play_pair")
    _need_dev()
    cases = [("debt, null rule", *_credit_case(3)), ("debt, K4", *_credit_case(4, rule="K4")),
             ("free reroll, K4", *_credit_case(4, free=1, rule="K4")), ("affordable, K4", *_credit_case(9, rule="K4"))]
    g = _rebuild(cases[0][1], cases[0][2], "A", 0).game
    g.step(A.Reroll())
    assert int(g.to_dict()["game"]["dollars"]) < 0, "Q5 test construction: the control's Reroll is not into debt"
    bad, n, out = _run_cases("Q5", m, cases, draws=(("A", 0),))
    want = {"debt, K4": (["BuyCard"], True), "free reroll, K4": (["BuyCard", "Reroll"], False),
            "affordable, K4": (["BuyCard", "Reroll"], False)}
    for (name, bank, draw), pair in out.items():
        c, t = pair.get("control") or {}, pair.get("treatment") or {}
        names = [s.get("action") for s in t.get("trace") or []]
        if name == "debt, null rule":
            if c.get("trace") != t.get("trace") or c.get("flags") != t.get("flags") or \
                    [s.get("action") for s in (c.get("trace") or [])][:1] != ["Reroll"]:
                bad.append(f"{name}: the null treatment does not take the control's Reroll into debt")
            continue
        steps, refused = want[name]
        if names[:len(steps)] != steps or (len(steps) == 1 and names[1:2] == ["Reroll"]):
            bad.append(f"{name}: treatment starts {names[:3]}, want {steps} then no Reroll" if refused else
                       f"{name}: treatment starts {names[:3]}, want {steps}")
        flags = t.get("flags") or {}
        if bool(flags.get("refused_first_action")) != refused or flags.get("refused_rr78") or \
                bool(flags.get("refused_recorded")) != refused:
            bad.append(f"{name}: flags {flags}")
    _fail("Q5", bad, n, "recorded first decisions not replayed under A6 19")


def _hand_game(i: int, j: int, edit=None):
    g = _rebuild(_pub(i, j), _desc(_ex(i, j)["visit"]), "A", 0).game
    g.step(A.NextRound())
    g.step(A.SelectBlind())
    d = g.to_dict()
    if edit:
        edit(d)
    return d


def test_q5_u_t_family():
    """Q5: `u_t` equals U_T (plan 4.2 with A1: enhancers and Strength by preferred-rank count, The Hanged Man by count
    then ascending ranks, Suit Tarots only at the preferred suit with non-preferred base suits, Death's rightmost donor
    and lowest receiver, Stone Cards never selected, a Wild Card by its base suit, face-down cards never targeted) for
    every L_T Tarot the development states hold, on three hands, each also with a Stone and a Wild Card, and with a
    face-down card."""
    m = _need("Q5", "round32_p2_arms", "u_t")
    _need_dev()
    tarots = [k for k in rules.L_T if k in _CARDS()]
    assert len(tarots) >= 12, f"Q5 test construction: only {len(tarots)} L_T Tarots in the development states"

    def stone_wild(d):
        d["areas"]["hand"][0]["center"], d["areas"]["hand"][1]["center"] = "m_stone", "m_wild"

    def face_down(d):
        d["areas"]["hand"][2]["facing"] = "back"
    bad, n, avail = [], 0, 0
    for i, j in ((1, 0), (5, 1), (9, 0)):
        for vname, edit in (("plain", None), ("stone and wild", stone_wild), ("face-down", face_down)):
            base = _hand_game(i, j, edit)
            for key in tarots:
                d = copy.deepcopy(base)
                top = int(d["sim"]["next_sort_id"])
                card = copy.deepcopy(_CARDS()[key])
                card["sort_id"] = top
                d["sim"]["next_sort_id"] = top + 1
                d["areas"]["consumables"] = [card]
                g = _game_of(d)
                want = _ref_ut_tuple(g, "consumables", 0)
                got = m.u_t(g, "consumables", 0)
                n += 1
                avail += want is not None
                if (None if got is None else tuple(got)) != want:
                    bad.append(f"{key} on hand {i}/{j} {vname}: {got!r}, U_T gives {want!r}")
    assert avail >= 20, f"Q5 test construction: only {avail} available U_T tuples"
    _fail("Q5", bad, n, "U_T choices that differ from plan 4.2 with A1")


def _pack_state(kind: str, contents, levels=None):
    """A synthetic open pack: a development shop whose `kind` booster is opened, its contents replaced."""
    for i in range(60):
        for j, ex in enumerate(_dev_doc(i)["exits"]):
            pub = _pub(i, j, 60)
            packs = [c for c in pub["areas/shop_booster"] if rules.pack_kind(c["center"]) == kind]
            if not _plain(pub) or not packs:
                continue
            g = _rebuild(pub, _desc(ex["visit"]), "A", 0).game
            g.step(A.OpenBooster(card_index=pub["areas/shop_booster"].index(packs[0])))
            d = g.to_dict()
            top = int(d["sim"]["next_sort_id"])
            cards = contents(d)
            for n, c in enumerate(cards):
                c["sort_id"] = top + n
            d["sim"]["next_sort_id"] = top + len(cards) + 1
            d["areas"]["pack_cards"] = cards
            for h, lv in (levels or {}).items():
                d["hands"][h]["level"] = lv
            return _game_of(d)
    raise AssertionError(f"Q5 test construction: no development shop with a {kind} pack")


def test_q5_pack_selectors_k2_and_k7():
    """Q5: `pack_pick` equals the frozen selector on synthetic open packs. K2: the Planet of T* first wherever it is,
    else the highest displayed hand level, then canonical engine hand order, then displayed order; SkipPack with no
    Planet. K7: the first card with an enhancement, seal or edition that fits T* (a plain fitting card and a special
    card that does not fit come first); SkipPack when none fits; on a two-pick pack the fit is recomputed after the
    first pick (A6 22, `_k7_two_picks`)."""
    m = _need("Q5", "round32_p2_arms", "pack_pick")
    _need_dev()
    planets = [k for k in _CARDS() if k in _PLANET_HAND]
    assert len(planets) >= 4, "Q5 test construction: too few Planets"

    def cards(keys):
        return lambda d: [copy.deepcopy(_CARDS()[k]) for k in keys]
    probe = _pack_state("Celestial", cards(planets[:1]))
    tstar = rules.t_star({"hands": probe.to_dict()["hands"]})
    tp = rules.PLANET[tstar]
    others = [k for k in planets if k != tp][:3]
    cases = []
    if tp in _CARDS():
        cases.append(("K2 T* planet last", _pack_state("Celestial", cards(others[:2] + [tp]))))
    a, b = _PLANET_HAND[others[0]], _PLANET_HAND[others[1]]
    cases.append(("K2 higher level second", _pack_state("Celestial", cards(others[:2]), {a: 1, b: 3})))
    cases.append(("K2 equal levels", _pack_state("Celestial", cards([others[1], others[0]]), {a: 2, b: 2})))
    cases.append(("K2 no planet", _pack_state("Celestial", cards([k for k in _CARDS() if k in rules.L_T][:2]))))
    bad = [f"{name}: {m.pack_pick('K2', g)!r}, selector {_ref_pick(g, 'K2')!r}" for name, g in cases
           if not _matches(m.pack_pick("K2", g), _ref_pick(g, "K2"))]
    n = len(cases)

    def standard(order):
        def build(d):
            st = _state_of(d)
            ctx = rules.context(st)
            fit = [c for c in d["areas"]["deck"] if rules.fits_brief(rc.card_brief(c), st, ctx)]
            unfit = [c for c in d["areas"]["deck"] if not rules.fits_brief(rc.card_brief(c), st, ctx)
                     and c["center"] == "c_base"]
            assert fit and unfit, "Q5 test construction: no fitting and non-fitting deck cards"
            plain_fit = dict(copy.deepcopy(fit[0]), center="c_base")
            special_unfit = dict(copy.deepcopy(unfit[0]), center="m_bonus")
            special_fit = dict(copy.deepcopy(fit[-1]), center="m_mult")
            pool = {"plain_fit": plain_fit, "special_unfit": special_unfit, "special_fit": special_fit}
            return [copy.deepcopy(pool[k]) for k in order]
        return build
    for order in (("plain_fit", "special_unfit", "special_fit"), ("special_fit", "plain_fit"),
                  ("plain_fit", "special_unfit")):
        g = _pack_state("Standard", standard(order))
        n += 1
        if not _matches(m.pack_pick("K7", g), _ref_pick(g, "K7")):
            bad.append(f"K7 {order}: {m.pack_pick('K7', g)!r}, selector {_ref_pick(g, 'K7')!r}")
    g = _pack_state("Standard", _k7_two_picks)
    c2 = rc.card_brief(g.to_dict()["areas"]["pack_cards"][1])
    st0 = _state_of(g.to_dict())
    assert rules.fits_brief(c2, st0, rules.context(st0)), "Q5 test construction: the second card does not fit at first"
    first = m.pack_pick("K7", g)
    n += 1
    if not _matches(first, A.PickPackCard(card_index=0, target_indices=())):
        bad.append(f"K7 two picks, first: {first!r}, selector picks the Queen of Hearts (index 0)")
    else:
        g.step(first)
        assert g.to_dict()["phase"] == "pack_opening" and _matches(_ref_pick(g, "K7"), A.SkipPack()), \
            "Q5 test construction: the first pick did not move the preferred rank"
        second = m.pack_pick("K7", g)
        n += 1
        if not _matches(second, A.SkipPack()):
            bad.append(f"K7 two picks, second: {second!r}; after the Queen the King no longer fits (A6 22: SkipPack)")
    _fail("Q5", bad, n, "pack picks that differ from the frozen selectors")


def _k7_two_picks(d: dict) -> list:
    """A Mega Standard pack (two picks) on a synthetic pool where T* is Flush House, Kings and Queens tie at two each
    (preferred rank King, ties to the higher) and Hearts lead: a special Queen of Hearts (fits by suit), then a
    special King of Clubs (fits by rank). Picking the Queen makes Queens the preferred rank, so the King stops
    fitting (A6 22: K7's fit is recomputed after each pick)."""
    by = {(int(c["base"]["id"]), c["base"]["suit"]): c for c in d["areas"]["deck"] if c.get("base")}
    need = [(13, "Spades"), (13, "Clubs"), (12, "Hearts"), (12, "Diamonds"), (2, "Hearts"), (3, "Hearts"),
            (4, "Hearts")]
    assert all(k in by for k in need), "Q5 test construction: the deck lacks a needed card"
    d["areas"]["deck"] = [copy.deepcopy(by[k]) for k in need]
    d["areas"]["hand"], d["areas"]["discard"] = [], []
    d["hands"]["Flush House"]["played"] = 10 ** 4
    d["pack"]["choices_remaining"] = 2
    st = _state_of(d)
    ctx = rules.context(st)
    assert (ctx["t_star"], ctx["rank"], ctx["suit"]) == ("Flush House", 13, "Hearts"), \
        f"Q5 test construction: context {ctx}"
    queen = dict(copy.deepcopy(by[(12, "Hearts")]), center="m_mult")
    king = dict(copy.deepcopy(by[(13, "Clubs")]), center="m_bonus")
    return [queen, king]


# ------------------------------------------------------------------------------------------------ Q6
def test_q6_horizon_from_the_next_blind_through_the_following_antes_boss():
    """Q6: for every anchor position (next blind in Antes 1-8, Small, Big or Boss), `horizon` runs from the next blind
    through the following ante's Boss, capped at the Ante 8 Boss (plan 6.4)."""
    m = _need("Q6", "round32_p2_policy", "horizon")
    _need_dev()
    base = _pub(1, 0)
    bad, n = [], 0
    for ante in range(1, 9):
        for slot in CELLS:
            p = _late(base, slot, ante)
            first = (ante - 1) * 3 + CELLS.index(slot)
            want = [_cell_name(i) for i in range(first, min(3 * ante + 2, 23) + 1)]
            n += 1
            got = m.horizon(copy.deepcopy(p))
            if list(got) != want:
                bad.append(f"A{ante}-{slot}: {got}, plan 6.4 gives {want}")
    _fail("Q6", bad, n, "anchor positions with a wrong horizon")


def test_q6_one_result_per_requested_target_and_cells_only_label():
    """Q6: requested cells inside the horizon get the replay's reach-and-clear result (cleared at `round_eval`, an
    earlier game over a failed reach-and-clear); a cell before the anchor or after the horizon is "unsupported" with
    reason "outside horizon"; changing the requested cells leaves both traces identical (A4 item 9)."""
    m = _need("Q6", "round32_p2_arms", "play_pair")
    _need_dev()
    pub, desc = _rule_case("K2", 0)
    hz = _horizon(pub)
    first = alloc.cell_order(hz[0])
    before = _cell_name((first[0] - 1) * 3 + first[1] - 1) if hz[0] != "A1-Small" else None
    after = _cell_name(alloc.cell_order(hz[-1])[0] * 3) if hz[-1] != "A8-Boss" else None
    variants = {"full horizon": hz, "first cell only": hz[:1], "last cell only": hz[-1:],
                "with cells outside": [x for x in (before, *hz, after) if x]}
    cases = [(name, pub, {**desc, "cells": cells}) for name, cells in variants.items()]
    bad, n, out = _run_cases("Q6", m, cases)
    for bank, draw in DRAWS:
        traces = {name: (out.get((name, bank, draw)) or {}).get("control", {}).get("trace") for name in variants}
        ttraces = {name: (out.get((name, bank, draw)) or {}).get("treatment", {}).get("trace") for name in variants}
        if len({json.dumps(t) for t in traces.values()}) != 1 or len({json.dumps(t) for t in ttraces.values()}) != 1:
            bad.append(f"{bank}:{draw}: the traces depend on the requested cells")
    assert before or after, "Q6 test construction: no cell outside the horizon"
    _fail("Q6", bad, n, "pairs whose per-target results are wrong or whose play depends on the cells")


def test_q6_a_mr_bones_save_is_a_clear():
    """Q6: a pinned synthetic anchor (development exit 364/8 with Mr. Bones, moved to the Ante 8 Boss) where draw A:2
    reaches `round_eval` on a Mr. Bones save: the cell is "cleared" with save true and the arm's bones_save flag set;
    the replay checks every other draw's results the same way."""
    m = _need("Q6", "round32_p2_arms", "play_pair")
    _need_dev()
    pub = _late(_pub(364, 8), "Boss", 8)
    assert "j_mr_bones" in {c["center"] for c in pub["areas/jokers"]}, "Q6 test construction: Mr. Bones not held"
    desc = _desc(_ex(364, 8)["visit"], rr78=STOP, cells=["A8-Boss"])
    rep = _ref_run(pub, desc, "A", 2, "control")
    assert rep["unsupported"] is None and "A8-Boss" in rep["saves"], \
        f"Q6 test construction: the pinned anchor does not save ({rep['unsupported']}, saves {rep['saves']})"
    bad, n, out = _run_cases("Q6", m, [("Mr. Bones", pub, desc)], draws=(("A", 2), ("A", 0)))
    pair = out.get(("Mr. Bones", "A", 2)) or {}
    r = ((pair.get("control") or {}).get("results") or {}).get("A8-Boss") or {}
    if r.get("outcome") != "cleared" or not r.get("save") or not (pair.get("control") or {}).get("flags", {}).get(
            "bones_save"):
        bad.append(f"A:2: the Mr. Bones save is {r}, flags {(pair.get('control') or {}).get('flags')}")
    _fail("Q6", bad, n, "Mr. Bones pairs not scored as a flagged clear")


# ------------------------------------------------------------------------------------------------ Q7
def _q7_cases() -> list:
    """(name, public, descriptor, expected reason or None where the reference decides per draw, draws)."""
    out = []
    ft = rc.split(_ex(0, 0)["snapshot"])[0]                     # Fortune Teller on the shelf, full board
    assert "j_fortune_teller" in {c["center"] for c in ft["areas/shop_jokers"]}, "Q7 test construction: 0/0 changed"
    v0 = _ex(0, 0)["visit"]
    hz0 = _horizon(ft)
    swap = _action("SwapJokersLeft", ft["areas/jokers"][1]["sort_id"])
    out.append(("anchor holds Fortune Teller", _pub(12, 0), _desc(_ex(12, 0)["visit"], rr78=STOP,
                                                                  cells=_horizon(_pub(12, 0))), "private history"))
    sat = copy.deepcopy(_pub(1, 0))
    card = copy.deepcopy(_CARDS()["j_satellite"])
    card["sort_id"] = 990001
    sat["areas/jokers"] = sat["areas/jokers"][:-1] + [card]
    out.append(("anchor holds Satellite", sat, _desc(_ex(1, 0)["visit"], rr78=STOP, cells=_horizon(sat)),
                "private history"))
    fi, fj = _find_free_slot_joker()
    two_free = _pub(fi, fj, 30)                                 # a free slot; Fortune Teller the only shelf joker
    ftc = copy.deepcopy(_CARDS()["j_fortune_teller"])
    ftc["sort_id"] = 990002
    two_free["areas/shop_jokers"] = [ftc] + [c for c in two_free["areas/shop_jokers"] if not c["center"].startswith("j_")]
    assert len(two_free["areas/jokers"]) >= 2, "Q7 test construction: the free-slot exit has fewer than two jokers"
    out.append(("S32 acquires Fortune Teller", two_free,
                _desc(_ex(fi, fj)["visit"], first=_action("SwapJokersLeft", two_free["areas/jokers"][1]["sort_id"]),
                      cells=_horizon(two_free)), "private history"))
    out.append(("R trial on a Fortune Teller board", ft, _desc(v0, first=swap, cells=hz0), None))
    ftsid = next(c["sort_id"] for c in ft["areas/shop_jokers"] if c["center"] == "j_fortune_teller")
    out.append(("recorded trade buys Fortune Teller", ft,
                _desc(v0, rr78={"rerolls": 0, "next": "trade", "sell_sid": ft["areas/jokers"][0]["sort_id"],
                                "buy_sid": ftsid}, cells=hz0), "private history"))
    fool = _pub(19, 6)
    fsid = next(c["sort_id"] for c in fool["areas/consumables"] if c["center"] == "c_fool")
    out.append(("recorded first action uses The Fool", fool,
                _desc(_ex(19, 6)["visit"], first=_action("UseConsumable", fsid), cells=_horizon(fool)),
                "private history"))
    shelf_fool = _pub(3, 3, 60)
    ssid = next(c["sort_id"] for c in shelf_fool["areas/shop_jokers"] if c["center"] == "c_fool")
    out.append(("recorded BuyAndUse of The Fool", shelf_fool,
                _desc(_ex(3, 3)["visit"], first=_action("BuyAndUse", ssid), cells=_horizon(shelf_fool)),
                "private history"))
    i, j = _find_full_board()
    ox = _late(_pub(i, j), "Boss", 8, "bl_ox")
    out.append(("active Ox before an exact value", ox, _desc(_ex(i, j)["visit"], rr78=STOP, cells=["A8-Boss"]),
                "private history"))
    full = _pub(i, j, 60)
    out.append(("refused recorded reroll at the cap", full,
                _desc(_ex(i, j)["visit"], kind="b", rr78={**STOP, "rerolls": 5, "next": "reroll"},
                      cells=_horizon(full)), "control refusal"))
    poor = _pub(i, j, 4)
    out.append(("refused recorded reroll below the floor", poor,
                _desc(_ex(i, j)["visit"], rr78={**STOP, "next": "reroll"}, cells=_horizon(poor)), "control refusal"))
    later, ldesc = _ft_later_shop()
    out.append(("S32 buys Fortune Teller in a later shop", later, ldesc, "private history", (("A", 22),)))
    return [x if len(x) == 5 else (*x, DRAWS) for x in out]


def _ft_later_shop() -> tuple:
    """(public, descriptor) pinned for draw A:22: development exit 4/0 (a free joker slot) with $150 and no private
    joker on the shelf, moved to the shop before the Ante 2 Small blind, kind (c): S32 buys Fortune Teller in a later
    shop of that draw (A3 item 2)."""
    fi, fj = 4, 0
    base = _pub(fi, fj, 150)
    base["areas/shop_jokers"] = [c for c in base["areas/shop_jokers"] if c["center"] not in PRIVATE]
    assert _plain(base) and len(base["areas/jokers"]) < 5, "Q7 test construction: 4/0 changed"
    pub = _late(base, "Small", 2)
    return pub, _desc(_ex(fi, fj)["visit"], kind="c", cells=_horizon(pub))


def _chicot(pub: dict) -> dict:
    """`pub` with its last joker replaced by Chicot (every Boss Blind disabled)."""
    p = copy.deepcopy(pub)
    c = copy.deepcopy(p["areas/jokers"][-1])
    c.update(center="j_chicot", sort_id=990010, edition=None)
    c["ability"]["extra"] = None
    p["areas/jokers"] = p["areas/jokers"][:-1] + [c]
    return p


def test_q7_unsupported_conditions_carry_their_reason_and_no_score():
    """Q7 (A6 7, 11, 12): Fortune Teller or Satellite held at the anchor or acquired in either arm (S32 in the
    qualifying visit or in a later shop, a recorded trade), an R trial on a Fortune Teller board, The Fool in the
    recorded first action (UseConsumable, BuyAndUse), an enabled Ox, checked on the active blind after SelectBlind,
    before an exact `most_played_poker_hand`, and a refused required control action (a recorded reroll at the cap or
    below the floor) make the pair "unsupported" with the frozen reason, the pair stops there, and no cell of either
    arm carries an outcome. An Ox at a post-Boss anchor (an exact value) and an Ox that Chicot disables are scored."""
    m = _need("Q7", "round32_p2_arms", "play_pair")
    _need_dev()
    cases = _q7_cases()
    later = next(x for x in cases if x[0] == "S32 buys Fortune Teller in a later shop")
    rep = _ref_run(later[1], later[2], "A", 22, "control")
    names = [s["action"] for s in rep["trace"]]
    assert rep["unsupported"] == "private history" and "CashOut" in names and names[-1] == "BuyCard", \
        f"Q7 test construction: the pinned later-shop Fortune Teller draw gives {rep['unsupported']}"
    bad, n = [], 0
    for name, pub, desc, reason, draws in cases:
        hits = 0
        for bank, draw in draws:
            n += 1
            try:
                pair = _play(m, pub, desc, bank, draw)
            except Exception as e:  # noqa: BLE001
                bad.append(f"{name} {bank}:{draw}: play_pair raised {type(e).__name__}: {e!s:.120}")
                continue
            bad += [f"{name} {p}" for p in _check_pair(pub, desc, bank, draw, pair)]
            if isinstance(pair, dict) and pair.get("status") == "unsupported":
                hits += 1
                if reason and not str(pair.get("reason")).startswith(reason):
                    bad.append(f"{name} {bank}:{draw}: reason {pair.get('reason')!r}, frozen reason {reason!r}")
            elif reason:
                bad.append(f"{name} {bank}:{draw}: status {pair.get('status') if isinstance(pair, dict) else pair!r}"
                           ", not unsupported")
        if reason is None and not hits and not any(_ref_run(pub, desc, b, d, a)["unsupported"]
                                                   for b, d in draws for a in ("control", "treatment")):
            raise AssertionError(f"Q7 test construction: {name} is supported at every test draw")
    i, j = _find_full_board()
    post = _late(_pub(i, j), "Small", 8, "bl_ox")
    desc = _desc(_ex(i, j)["visit"], rr78=STOP, cells=_horizon(post))
    pair = _play(m, post, desc, "A", 0)
    n += 1
    bad += [f"post-Boss Ox {p}" for p in _check_pair(post, desc, "A", 0, pair)]
    off = _chicot(_late(_pub(i, j), "Boss", 8, "bl_ox"))
    odesc = _desc(_ex(i, j)["visit"], rr78=STOP, cells=["A8-Boss"])
    assert _ref_run(off, odesc, "A", 0, "control")["unsupported"] is None, "Q7 test construction: Chicot's Ox stops"
    pair = _play(m, off, odesc, "A", 0)
    n += 1
    bad += [f"Ox disabled by Chicot {p}" for p in _check_pair(off, odesc, "A", 0, pair)]
    if not isinstance(pair, dict) or pair.get("status") != "ok":
        bad.append(f"Ox disabled by Chicot: status {pair.get('status') if isinstance(pair, dict) else pair!r}, not ok")
    _fail("Q7", bad, n, "unsupported conditions without their reason, or scored")


# ------------------------------------------------------------------------------------------------ Q9
def test_q9_isolation_state_covers_the_rngs_and_the_inputs():
    """Q9: `isolation_state(public, descriptor)` is equal across two reads and changes when `random`'s state, numpy's
    global generator, any of five public leaves, or the descriptor changes."""
    m = _need("Q9", "round32_p2_arms", "isolation_state")
    _need_dev()
    pub, desc = _rule_case("K2", 0)
    s0 = m.isolation_state(pub, desc)
    assert m.isolation_state(pub, desc) == s0, "Q9: two reads of an unchanged process differ"
    bad, n = [], 0

    def changed(name, fn, undo):
        nonlocal n
        n += 1
        fn()
        try:
            if m.isolation_state(pub, desc) == s0:
                bad.append(f"{name}: isolation_state did not change")
        finally:
            undo()
    st = random.getstate()
    changed("random.random()", lambda: random.random(), lambda: random.setstate(st))
    nst = np.random.get_state()
    changed("numpy global draw", lambda: np.random.random(), lambda: np.random.set_state(nst))
    for key in ("game/dollars", "areas/deck", "areas/jokers", "hands", "round_resets/ante"):
        keep = copy.deepcopy(pub[key])

        def mut(key=key):
            v = pub[key]
            if isinstance(v, list):
                v.append(copy.deepcopy(v[0]) if v else 1)
            elif isinstance(v, dict):
                v["zz"] = 1
            else:
                pub[key] = v + 1

        def undo(key=key, keep=keep):
            pub[key] = copy.deepcopy(keep)
        changed(f"public {key}", mut, undo)
    keep_t = desc["token"]
    changed("descriptor token", lambda: desc.__setitem__("token", "other"), lambda: desc.__setitem__("token", keep_t))
    _fail("Q9", bad, n, "perturbations isolation_state misses")


def test_q9_play_pair_asserts_isolation_around_each_continuation(monkeypatch):
    """Q9: a continuation that draws from `random`, draws from numpy's global generator, or changes the caller's
    public record (injected inside AO v1's board read, which every exit runs) makes `play_pair` raise AssertionError;
    an unperturbed pair leaves both generators and its inputs unchanged."""
    m = _need("Q9", "round32_p2_arms", "play_pair", "isolation_state")
    _need_dev()
    pub, desc = _rule_case("K2", 0)
    r0, n0 = random.getstate(), np.random.get_state()
    p0, d0 = rc.canon(pub), rc.canon(desc)
    m.play_pair(pub, desc, "A", 0)
    assert random.getstate() == r0, "Q9: play_pair moved the global random state"
    n1 = np.random.get_state()
    assert n1[0] == n0[0] and np.array_equal(n1[1], n0[1]) and n1[2:] == n0[2:], \
        "Q9: play_pair moved numpy's global generator"
    assert rc.canon(pub) == p0 and rc.canon(desc) == d0, "Q9: play_pair changed its inputs"
    real = jor.board_ctx
    perturb = {"random": lambda: random.random(), "numpy": lambda: np.random.random(),
               "public": lambda: pub.__setitem__("game/dollars", int(pub["game/dollars"]) + 1)}
    bad = []
    for name, fn in perturb.items():
        keep = copy.deepcopy(pub)

        def hooked(*a, fn=fn, **k):
            fn()
            return real(*a, **k)
        monkeypatch.setattr(jor, "board_ctx", hooked)
        try:
            m.play_pair(pub, desc, "A", 0)
            bad.append(f"{name}: play_pair returned after the continuation changed it")
        except AssertionError:
            pass
        except Exception as e:  # noqa: BLE001
            bad.append(f"{name}: play_pair raised {type(e).__name__} ({e!s:.80}), not AssertionError")
        finally:
            monkeypatch.setattr(jor, "board_ctx", real)
            pub.clear()
            pub.update(keep)
    _fail("Q9", bad, len(perturb), "perturbations play_pair did not assert")


# ------------------------------------------------------------------------------------------------ dispatcher data
def _capture_docs():
    """One game's capture documents in the writer's shape (stage 1 r1's `_g2_real_firing`: a Round 24 exit whose RR78
    firing rerolls; a kind (a) exit row at k = 0 and a kind (b) row per k >= 1), each row completed with the fields the
    capture writer records and `round32_rules` reads (shelf, cash, slots, counts, pack, resolved)."""
    import test_round32_p2_stage1_r1 as R1
    got = R1._g2_real_firing()
    assert got is not None, "Q8 test construction: no Round 24 exit with a rerolling firing"
    docs, key, deal, n = got
    for row in docs["records"]["decisions"]:
        pub, hid = rc.record_state(docs["public"], docs["hidden"], int(row["public_ref"]))
        dj = rc.jsonable(rc.reassemble(pub, hid))
        g, areas = dj["game"], dj["areas"]
        row.update(dollars=int(g["dollars"]), shelf=rc.shelf_of(dj), joker_slots=int(g["joker_slots"]),
                   jokers_held=len(areas["jokers"]), consumable_slots=int(g["consumable_slots"]),
                   consumables_held=len(areas["consumables"]), pack=None, targeting={}, table=[],
                   reroll_cost=dj["current_round"]["reroll_cost"], free_rerolls=dj["current_round"]["free_rerolls"],
                   resolved={"index": None, "type": rc.REROLL, "entity": None, "cards": None, "entity_sid": None,
                             "entity_key": "", "card_sids": None})
    return docs, key, deal, n


def _selecting_rule(docs: dict, row: dict) -> str | None:
    pub, _ = rc.record_state(docs["public"], docs["hidden"], int(row["public_ref"]))
    for r in ROSTER[:-1]:
        if rules.evaluate(r, row, pub).status == "select":
            return r
    return None


def _first(row: dict) -> list:
    return [row["step"], row["order"], row["kind"]]


def _relabel(v, old: tuple, new: tuple):
    """`v` with copy-deal `old` renamed `new` everywhere: copy and deal fields, firing keys, artifact keys."""
    (oc, od), (nc, nd) = old, new
    if isinstance(v, dict):
        out = {}
        for k, x in v.items():
            if k == "copy" and x == oc:
                out[k] = nc
            elif k == "deal" and x == od:
                out[k] = nd
            else:
                out[k] = _relabel(x, old, new)
        return out
    if isinstance(v, list):
        if len(v) == 5 and v[:2] == [oc, od] and v[4] in ("a", "b", "c"):
            return [nc, nd, *v[2:]]
        return [_relabel(x, old, new) for x in v]
    if isinstance(v, str) and v.startswith(f"{oc}:{od}:"):
        return f"{nc}:{nd}:" + v[len(f"{oc}:{od}:"):]
    return v


def _strip_token(x):
    if isinstance(x, dict):
        return {k: _strip_token(v) for k, v in x.items() if k != "token"}
    if isinstance(x, list):
        return [_strip_token(v) for v in x]
    return x


# ------------------------------------------------------------------------------------------------ Q2
def test_q2_prepared_input_ignores_hidden_leaves_and_capture_identities():
    """Q2: `prepare`'s worker input (public part and descriptor) is identical, apart from the routing token, when the
    game's copy, deal and firing key are renamed everywhere in the capture documents, and when any hidden-part leaf
    outside the frozen exact list changes (every such leaf of the anchor's hidden record, up to 200 spread evenly).
    It holds no copy, deal, firing key or capture path; the token holds none either and is not a plain digest of
    them."""
    d = _need("Q2", "round32_p2_dispatch", "prepare")
    _need_dev()
    docs, key, deal, _ = _capture_docs()
    row = docs["records"]["decisions"][0]
    rule = _selecting_rule(docs, row)
    assert rule, "Q8 test construction: no roster rule selects at the exit row"
    base = d.prepare(rule, copy.deepcopy(docs), _first(row), "pass")
    assert base["ok"], f"Q2: prepare refused a clean anchor ({base['reason']})"
    copy_ = int(docs["records"]["copy"])
    bad, n = [], 0
    renamed = _relabel(copy.deepcopy(docs), (copy_, deal), (3, 987654321))
    other = d.prepare(rule, renamed, _first(row), "pass")
    n += 1
    if not other["ok"] or _strip_token([other["public"], other["descriptor"]]) != \
            _strip_token([base["public"], base["descriptor"]]):
        bad.append("renaming the copy, deal and firing key changed the worker input")
    text = json.dumps([base["public"], base["descriptor"]])
    for ident in (str(deal), key, f"{copy_}:{deal}"):
        n += 1
        if ident in text:
            bad.append(f"the worker input contains the capture identity {ident!r}")
    tok = str(base["descriptor"]["token"])
    spellings = [str(deal), key, f"{copy_}:{deal}", f"{rule}:{copy_}:{deal}", f"{copy_}_{deal}"]
    digests = {f(s.encode()).hexdigest() for s in spellings for f in (hashlib.sha256, hashlib.sha1, hashlib.md5)}
    n += 1
    if any(s in tok for s in spellings) or any(tok in h or h.startswith(tok) for h in digests if len(tok) >= 8):
        bad.append(f"the routing token {tok!r} carries or digests a capture identity")
    hid_rec = docs["hidden"]["records"][int(row["public_ref"])]
    tree = {k: docs["hidden"]["blobs"][h] for k, h in hid_rec["parts"]["tree"].items()}
    exact = set(pm.EXACT_FIELDS)
    full = lambda k, p: "/".join([k, *map(str, p)])                       # noqa: E731
    leaves = [(k, p) for k, v in tree.items() for p in _leaf_paths(v)
              if not any(full(k, p) == x or full(k, p).startswith(x + "/") for x in exact)]
    assert len(leaves) > 50, f"Q2 test construction: only {len(leaves)} hidden leaves"
    step = max(1, len(leaves) // 200)
    for k, p in leaves[::step]:
        mutated = copy.deepcopy(docs)
        v = copy.deepcopy(tree[k])
        if p:
            parent = v
            for x in p[:-1]:
                parent = parent[x]
            parent[p[-1]] = _bump(parent[p[-1]])
        else:
            v = _bump(v)
        h = rc.sha(v)
        mutated["hidden"]["blobs"][h] = v
        mutated["hidden"]["records"][int(row["public_ref"])]["parts"]["tree"][k] = h
        got = d.prepare(rule, mutated, _first(row), "pass")
        n += 1
        if not got["ok"]:
            continue                                     # a leaf the checker compares: refused, never repaired
        if _strip_token([got["public"], got["descriptor"]]) != _strip_token([base["public"], base["descriptor"]]):
            bad.append(f"hidden leaf {k}/{'/'.join(map(str, p))} changed the worker input")
    _fail("Q2", bad, n, "capture identities or hidden leaves that reached the worker input")


def _leaf_paths(v, p: tuple = ()):
    if isinstance(v, dict) and v:
        for k, x in v.items():
            yield from _leaf_paths(x, p + (k,))
    elif isinstance(v, list) and v:
        for i, x in enumerate(v):
            yield from _leaf_paths(x, p + (i,))
    else:
        yield p


def _bump(v):
    if isinstance(v, bool):
        return not v
    if isinstance(v, (int, float)):
        return v + 1
    if isinstance(v, str):
        return v + "~"
    if v is None:
        return 7
    return [v]


_DENY_CHILD = r"""
import glob, gzip, io, json, os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import round32_p2_dispatch as d
roots = json.loads(sys.argv[2]); outside = sys.argv[3]; link = sys.argv[4]
d.deny(roots)
cap, fix = Path(roots[0]), Path(roots[1])
tries = {
    "open": lambda: open(cap / "records" / "g.json.gz", "rb").read(),
    "os.open": lambda: os.close(os.open(str(cap / "records" / "g.json.gz"), os.O_RDONLY)),
    "gzip.open": lambda: gzip.open(cap / "records" / "g.json.gz").read(),
    "Path.read_bytes": lambda: (fix / "f.json.gz").read_bytes(),
    "io.open": lambda: io.open(str(fix / "f.json.gz"), "rb").read(),
    "bytes path": lambda: open(os.fsencode(str(cap / "records" / "g.json.gz")), "rb").read(),
    "symlink into the root": lambda: open(link, "rb").read(),
    "dot-dot traversal": lambda: open(str(cap / ".." / cap.name / "records" / "g.json.gz"), "rb").read(),
    "relative path": lambda: (os.chdir(str(cap.parent)), open(os.path.join(cap.name, "records", "g.json.gz"), "rb").read()),
    "os.listdir": lambda: os.listdir(str(cap / "records")),
    "os.scandir": lambda: list(os.scandir(str(fix))),
    "Path.iterdir": lambda: list((cap / "records").iterdir()),
    "archive": lambda: open(Path(roots[2]) / "a.json.gz", "rb").read(),
}
silent = {                                       # these swallow the PermissionError: they must return no entry
    "os.walk": lambda: [x for _, ds, fs in os.walk(str(cap)) for x in ds + fs],
    "glob": lambda: glob.glob(str(cap / "records" / "*")) + glob.glob(str(fix / "*")),
    "Path.rglob": lambda: list(fix.rglob("*")),
}
out = {}
for name, fn in tries.items():
    try:
        fn()
        out[name] = "opened"
    except PermissionError:
        out[name] = "denied"
    except Exception as e:
        out[name] = "error " + type(e).__name__
for name, fn in silent.items():
    try:
        out[name] = "denied" if not fn() else "listed"
    except PermissionError:
        out[name] = "denied"
    except Exception as e:
        out[name] = "error " + type(e).__name__
try:
    open(outside, "rb").read()
    out["outside"] = "opened"
except Exception as e:
    out["outside"] = "error " + type(e).__name__
print(json.dumps(out))
"""


def test_q2_a_worker_cannot_open_or_list_capture_fixture_or_archive_paths(tmp_path):
    """Q2 (A6 15): in a process where `deny(roots)` ran (what every worker does with its `--deny` roots), every way of
    reading a file or listing a folder under a capture, fixture or archive root is refused with PermissionError
    (builtin open, os.open, gzip, pathlib, io, a bytes path, a symlink into the root, a dot-dot path, a relative path,
    listdir, scandir, Path.iterdir), and os.walk, glob and Path.rglob return no entry; a file outside the roots still
    opens. `worker_argv` passes each root as `--deny ROOT`."""
    d = _need("Q2", "round32_p2_dispatch", "deny", "worker_argv")
    cap, fix, arc = tmp_path / "capture", tmp_path / "fixtures", tmp_path / "archive"
    for p, name in ((cap / "records", "g.json.gz"), (fix, "f.json.gz"), (arc, "a.json.gz")):
        p.mkdir(parents=True)
        (p / name).write_bytes(gzip.compress(b"{}"))
    outside = tmp_path / "outside.txt"
    outside.write_text("ok")
    link = tmp_path / "innocent.json.gz"
    link.symlink_to(cap / "records" / "g.json.gz")
    roots = [str(cap), str(fix), str(arc)]
    r = subprocess.run([sys.executable, "-c", _DENY_CHILD, str(ROOT / "scripts"), json.dumps(roots), str(outside),
                        str(link)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, f"Q2: the denial child failed: {r.stderr[-600:]}"
    got = json.loads(r.stdout.strip().splitlines()[-1])
    bad = [f"{k}: {v}" for k, v in got.items() if k != "outside" and v != "denied"]
    if got.get("outside") != "opened":
        bad.append(f"a path outside the roots: {got.get('outside')}")
    argv = d.worker_argv(roots)
    for root in roots:
        if not any(argv[i] == "--deny" and argv[i + 1] == root for i in range(len(argv) - 1)):
            bad.append(f"worker_argv does not pass --deny {root}")
    _fail("Q2", bad, len(got) + len(roots), "reads of denied paths that were not refused")


# ------------------------------------------------------------------------------------------------ CLI harness
_WRAP = r"""
import json, os, sys
fds = []
for x in os.listdir("/proc/self/fd"):
    try:
        fds.append([int(x), os.readlink(f"/proc/self/fd/{x}")])
    except OSError:
        pass
log, real = sys.argv[1], json.loads(sys.argv[2])
data = sys.stdin.buffer.read()
pid = os.getpid()
with open(os.path.join(log, f"{pid}.stdin"), "wb") as f:
    f.write(data)
with open(os.path.join(log, f"{pid}.json"), "w") as f:
    json.dump({"argv": real, "pid": pid, "fds": fds}, f)
if "isofail" in json.loads(data)["descriptor"]["token"]:
    raise AssertionError("isolation_state changed around a continuation")
fd = os.open(os.path.join(log, f"{pid}.stdin"), os.O_RDONLY)
os.dup2(fd, 0)
os.close(fd)
os.execv(real[0], real)
"""


@functools.lru_cache(maxsize=None)
def _cheap_anchor(n: int = 4) -> tuple:
    """Cheap synthetic units: development exits moved to the Ante 8 Boss under The House (every hand face down, so no
    previews), with a recorded RR78 stop: one blind per draw."""
    out = []
    for i in range(min(40, len(_dev_paths()))):
        p = _pub(i, 0)
        if _plain(p) and len(p["areas/jokers"]) >= 5:
            out.append((i, _late(p, "Boss", 8, "bl_house")))
        if len(out) == n:
            break
    return tuple(out)


def _instant_anchor() -> tuple:
    """A unit whose every pair the map refuses at once (Satellite held: "private history"): a worker that costs only
    its start-up."""
    sat = copy.deepcopy(_pub(1, 0))
    card = copy.deepcopy(_CARDS()["j_satellite"])
    card["sort_id"] = 990001
    sat["areas/jokers"] = sat["areas/jokers"][:-1] + [card]
    return sat, _ex(1, 0)["visit"]


def _units(names: list[str], *, slow: str | None = None, instant: bool = False) -> list[dict]:
    out = []
    anchors = _cheap_anchor()
    for n, name in enumerate(names):
        i, pub = anchors[n % len(anchors)]
        visit = _ex(i, 0)["visit"]
        if name == slow:
            pub = _pub(1, 0)
        if instant:
            pub, visit = _instant_anchor()
        out.append({"unit": name, "rule": "K2", "hash": hashlib.sha256(name.encode()).hexdigest(), "copy": 1 + n % 3,
                    "deal": 900000000 + n, "firing": f"{1 + n % 3}:{900000000 + n}:9:60", "ok": True, "reason": None,
                    "public": pub, "descriptor": _desc(visit, rr78=STOP, token=f"tok-{n:04d}-{name[:3]}",
                                                       cells=["A8-Boss"] if name != slow else _horizon(pub))})
    return out


def _refused(name: str, reason: str = "reconstruction gap") -> dict:
    return {"unit": name, "rule": "K2", "hash": hashlib.sha256(name.encode()).hexdigest(), "copy": 1, "deal": 900000999,
            "firing": "1:900000999:9:60", "ok": False, "reason": reason, "public": None, "descriptor": None}


_BOUND: dict = {}
_FIXTURE_CHARGE: dict = {}                     # resolved ledger -> seconds the fixture's own timing launches charged


def _campaign_argv(ledger) -> list[str]:
    """Stage 2a r3 fix ruling 2 (setup only): `["--campaign", PATH]` naming a synthetic pinned campaign record whose
    host ledger is `ledger`, with no prior outputs and an empty capture index (every pin holds). Timing and run
    launches through `round32_p2_dispatch.main` need a campaign record. Written beside the ledger."""
    ledger = Path(ledger)
    folder = ledger.parent / f"{ledger.name}.campaign"
    folder.mkdir(parents=True, exist_ok=True)
    files = {"phase1_result": ("phase1_result.json.gz", gzip.compress(b'{"table": []}', mtime=0)),
             "sample": ("sample.tsv", b"copy\tdeal\twon\tend_cell\tdesign_weight\n"),
             "coverage": ("coverage.json", b'{"complete": true}'), "gate": ("gate.json", b'{"verdict": "pass"}'),
             "capture_index": ("capture_index.json", b'{"games": []}')}
    record = {"ledger": str(ledger), "outputs": []}
    for name, (fname, data) in files.items():
        (folder / fname).write_bytes(data)
        record[name] = {"path": str(folder / fname), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    path = folder / "campaign.json"
    path.write_text(json.dumps(record))
    return ["--campaign", str(path)]


def _exact_timing(units: list, ledger, out, *, wall: float, workers: int = 1, cap: float = 1e12) -> dict:
    """A real timing launch through `round32_p2_dispatch.main` on `ledger` (stage 2a r2 ruling 1: the genuine receipt
    and ledger charge a D log needs), whose workers are process doubles that answer at once with a valid timing output
    on a frozen clock, so the launch charges exactly `wall` seconds. Returns the receipt."""
    from types import SimpleNamespace
    from unittest.mock import patch as _patch
    import round32_p2_dispatch as disp
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    uf = out.parent / f"{out.name}.units.json"
    uf.write_text(json.dumps(units))

    def _pair(token: str, cells: list, draw: int) -> dict:
        # Stage 2a r3 call 2: a valid synthetic draw record (round32_p2_arms PAIR, ok, every requested cell cleared
        # without a save, consistent flags), not an empty object; the worker's shape keeps a trace on every draw.
        arm = {"start_hash": f"s{draw}", "trace": [], "exit_cash": 4, "hand_decisions": 1, "adapter_rr78": False,
               "results": {c: {"outcome": "cleared", "reason": None, "save": False} for c in cells},
               "flags": dict.fromkeys(("refused_recorded", "refused_rr78", "refused_first_action", "face_down",
                                       "bones_save"), False)}
        return {"token": token, "status": "ok", "reason": None, "cash_diff": 0, "control": arm,
                "treatment": copy.deepcopy(arm)}

    class _Double:
        def __init__(self, u, argv, payload):
            job = json.loads(payload)
            self.unit, self.t0 = u, disp.time.monotonic()
            tok, cells = job["descriptor"]["token"], list(job["descriptor"]["cells"])
            self.box = {"out": json.dumps({"token": tok,
                                           "pairs": {b: [_pair(tok, cells, i) for i in range(int(job["D"]))]
                                                     for b in ("A", "B")}}).encode(),
                        "err": b""}
            self.p = SimpleNamespace(poll=lambda: 0, pid=0, returncode=0, wait=lambda *a, **k: 0)
            self.thread = SimpleNamespace(join=lambda *a, **k: None)

        def ended(self):
            return self.t0 + wall

        def kill(self):
            pass

        def signal(self, sig):
            pass
    with _patch.object(disp, "_Proc", _Double), _patch.object(disp.time, "monotonic", lambda: 0.0), \
            _patch.object(disp.time, "sleep", lambda t: None):
        disp.main(["timing", "--units", str(uf), "--out", str(out), "--ledger", str(ledger), "--workers", str(workers),
                   "--cap-seconds", repr(float(cap)), *_campaign_argv(ledger)])    # r3 fix ruling 2: the campaign pin
    receipt = json.loads((out / "timing_receipt.json").read_text())
    assert receipt.get("complete") and receipt.get("wall_seconds") == wall, \
        f"test construction: the exact timing launch did not complete at {wall} s ({receipt})"
    return receipt


def _allocation_units(units: list) -> tuple:
    """(frames, allocation, rows): one allocated work unit per row of `units`, in the rows' dispatch order (stage 2a
    r2 ruling 1): each row takes the identity (rule, copy, deal, hash, units) of the work unit at its position, so the
    rows are an allocation's own work units, with their names, inputs and dispatch order kept."""
    import round32_p2_dispatch as disp
    ordered = disp._ordered(copy.deepcopy(units))
    n, picked, deal = len(ordered), [], 700000000
    for i, u in enumerate(ordered):
        lo, hi = i * 2 ** 256 // n, (i + 1) * 2 ** 256 // n
        while True:
            deal += 1
            unit = alloc.Unit(u["rule"], 1, deal, "A8-Boss", "loss", 1.0)
            if lo <= int(unit.hash, 16) < hi:
                break
        picked.append(unit)
    frames: dict = {}
    for unit in picked:
        frames.setdefault(unit.rule, alloc.RuleFrames([], [], [])).loss.append(unit)
    allocation = alloc.allocate(frames)
    work = disp.work_units(allocation)
    assert len(work) == n, f"test construction: {len(work)} allocated work units for {n} rows"
    rows = [dict(u, rule=w["rule"], copy=w["copy"], deal=w["deal"], hash=w["hash"], units=w["units"])
            for u, w in zip(ordered, work)]
    assert [r["unit"] for r in disp._ordered(copy.deepcopy(rows))] == [u["unit"] for u in ordered], \
        "test construction: the allocated identities changed the dispatch order"
    return frames, allocation, rows


def _genuine_run_inputs(core: dict, units: list, ledger, cap: float) -> tuple:
    """(rows, D log, hard cap) for a run of `units` on `ledger` under a genuine D log (stage 2a r2 ruling 1): the rows
    take allocated identities (`_allocation_units`), an exact-wall timing launch (`_exact_timing`) charges the ledger,
    and `round32_p2_dlog.write_dlog` sets D = 32 from that receipt. The test's `cap` is the hard cap less the charges
    the test itself made: the fixture's own timing charges are added to the hard cap the run is given. With no
    forecast (`core`'s forecast 1e8 or more) the forecast is 0.75 of the remaining cap, so the hard cap binds first;
    with a forecast F the remaining cap is 2 F, so 1.5 x F binds first. A spent cap gives no D log (the run exits
    capped). The same rows, ledger, cap, worker count and forecast give the same D log, so a rerun keeps its binding.
    `core`'s D and host, where they differ from the genuine D log's, replace them (a D log the run must refuse)."""
    from fractions import Fraction
    import round32_p2_dispatch as disp
    import round32_p2_dlog as dlog_mod
    led = os.path.realpath(str(ledger))
    fc, workers = core.get("forecast_seconds"), core["workers"]
    given = fc is not None and fc < 1e8
    ident = sorted(units, key=lambda u: u["unit"])
    key = (led, rc.canon([[u["unit"], u["ok"], u.get("reason"), u.get("public"), u.get("descriptor")] for u in ident]),
           float(cap), workers, fc if given else None)
    if key not in _BOUND:
        frames, allocation, rows = _allocation_units(units)
        fixture = _FIXTURE_CHARGE.get(led, 0.0)
        prior = sum(float(r["wall_seconds"]) for r in disp._jsonl(Path(ledger)))
        n, timed = len(rows), min(disp.TIMING_UNITS, sum(1 for r in rows if r["ok"]))
        F, R = (float(fc), 2 * float(fc)) if given else (0.75 * (cap - (prior - fixture)), cap - (prior - fixture))
        if R <= 0 or timed == 0:
            _BOUND[key] = (rows, {}, float(cap) + fixture)
        else:
            W = float(Fraction(F) * timed / n)
            tout = Path(ledger).parent / f"TIMING-fixture-{time.monotonic_ns()}"
            receipt = _exact_timing(rows, ledger, tout, wall=W, workers=workers)
            _FIXTURE_CHARGE[led] = fixture + W
            hard = prior + W + R if given else float(cap) + fixture + W
            dl = dlog_mod.write_dlog(receipt, ledger, allocation, frames=frames, units=rows, units_of=None,
                                     cap_seconds=hard, workers=workers, out=tout / "dlog.json",
                                     units_out=tout / "scoring.json")
            assert dl.get("D") == 32, f"test construction: the genuine D log chose D {dl.get('D')}"
            _BOUND[key] = (rows, dl, hard)
    rows, dl, hard = _BOUND[key]
    over = {k: core[k] for k in ("D", "host") if dl and k in core and core[k] != dl.get(k)}
    return copy.deepcopy(rows), (dict(dl, **over) if dl else {}), hard


def _cli(d, monkeypatch, tmp_path, mode: str, units: list, *, workers: int = 2, cap: float = 600.0,
         forecast: float = 1e9, D: int = 32, deny=(), out=None, log=None, ledger=None, dlog: dict | None = None):
    """Runs the dispatcher in this process with every worker spawned through a logging wrapper (stdin, pid, open
    descriptors). Returns (OUT, spawns, wall seconds, {"units", "d_log", "ledger"} paths)."""
    log = Path(log or tmp_path / f"spawn-{time.monotonic_ns()}")
    log.mkdir(parents=True, exist_ok=True)
    wrap = tmp_path / "wrap.py"
    wrap.write_text(_WRAP)
    real = d.worker_argv

    def logged(*a, **k):
        return [sys.executable, str(wrap), str(log), json.dumps(real(*a, **k))]
    uf = tmp_path / f"units-{time.monotonic_ns()}.json"
    dl = tmp_path / f"dlog-{time.monotonic_ns()}.json"
    out = Path(out or tmp_path / "OUT")
    led = Path(ledger or tmp_path / "ledger.jsonl")
    core = dlog if dlog is not None else {"D": D, "loss_cap": 600, "clear_cap": 600, "work_units": len(units),
                                          "forecast_seconds": forecast, "shortfall": False, "workers": workers,
                                          "host": socket.gethostname()}
    if mode == "run":                                  # stage 2a r2 ruling 1: a genuine D log on the run's ledger
        units, bound, cap = _genuine_run_inputs(core, units, led, cap)
        dl.write_text(json.dumps(bound))
    else:
        dl.write_text(json.dumps(core))
    uf.write_text(json.dumps(units))
    monkeypatch.setattr(d, "worker_argv", logged)
    argv = [mode, "--units", str(uf), "--out", str(out), "--ledger", str(led), "--workers", str(workers),
            "--cap-seconds", repr(float(cap)), *_campaign_argv(led)]       # r3 fix ruling 2: the campaign pin
    if mode == "run":
        argv += ["--d-log", str(dl)]
    for r in deny:
        argv += ["--deny", str(r)]
    t0 = time.monotonic()
    try:
        d.main(argv)
    except SystemExit:
        pass
    finally:
        monkeypatch.setattr(d, "worker_argv", real)
    spawns = [json.loads(p.read_text()) for p in sorted(log.glob("*.json"))]
    for s in spawns:
        s["stdin"] = (log / f"{s['pid']}.stdin").read_bytes()
    return out, spawns, time.monotonic() - t0, {"units": str(uf), "d_log": str(dl), "ledger": str(led)}


def _jsonl(p: Path) -> list[dict]:
    p = Path(p)
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def _exit(out: Path) -> dict:
    p = Path(out) / "exit.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _alive(pid: int) -> bool:
    try:
        st = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return False
    return st.split(")")[-1].split()[0] not in ("Z", "X")


def _has_deny(argv: list, root: str) -> bool:
    want = os.path.realpath(str(root))
    return any(argv[i] == "--deny" and os.path.realpath(argv[i + 1]) == want for i in range(len(argv) - 1))


def test_q2_worker_stdin_is_the_public_input_alone(monkeypatch, tmp_path, capfd):
    """Q2 (A6 15, 18): two units whose public part and descriptor are equal apart from the routing token, and whose
    copy, deal and firing key differ, send workers stdin that is exactly {"public", "descriptor", "D"}, equal apart from
    the token, with no copy, deal, firing key or path in it; their outputs are equal apart from the token. Each worker
    is denied the --deny roots, the units file, the allocation log and OUT, and inherits no descriptor beyond 0, 1 and
    2. A unit that failed `prepare` is not played and is listed under "refused" with its reason."""
    d = _need("Q2", "round32_p2_dispatch", "main", "worker_argv")
    _need_dev()
    units = _units(["twin-a", "twin-b"])
    units[1]["public"], units[1]["descriptor"] = copy.deepcopy(units[0]["public"]), \
        dict(copy.deepcopy(units[0]["descriptor"]), token="tok-other")
    units.append(_refused("refused-c"))
    deny = [str(tmp_path / "capture"), str(tmp_path / "fixtures")]
    out, spawns, _, paths = _cli(d, monkeypatch, tmp_path, "run", units, deny=deny)
    bad = []
    assert len(spawns) == 2, f"Q2: {len(spawns)} worker spawns for 2 playable units and 1 refused unit"
    payloads = [json.loads(s["stdin"]) for s in spawns]
    for s, p in zip(spawns, payloads):
        if sorted(p) != ["D", "descriptor", "public"]:
            bad.append(f"worker stdin keys {sorted(p)}")
        text = s["stdin"].decode()
        for u in units:
            for ident in (str(u["deal"]), u["firing"], u["unit"], str(tmp_path)):
                if ident in text:
                    bad.append(f"worker stdin holds {ident!r}")
        for root in (*deny, paths["units"], paths["d_log"], str(out)):
            if not _has_deny(s["argv"], root):
                bad.append(f"a worker was spawned without --deny {root}")
        extra = [f for f in s.get("fds", []) if f[0] > 2]
        if extra:
            bad.append(f"a worker inherited descriptors {extra}")
    if _strip_token(payloads[0]) != _strip_token(payloads[1]):
        bad.append("the two workers' stdin differ apart from the routing token")
    res = [json.loads(gzip.decompress((out / "units" / f"{u['unit']}.json.gz").read_bytes())) for u in units[:2]
           if (out / "units" / f"{u['unit']}.json.gz").exists()]
    if len(res) != 2 or _strip_token(res[0]["pairs"]) != _strip_token(res[1]["pairs"]):
        bad.append("the two units' outputs differ apart from the routing token (or are missing)")
    ex = _exit(out)
    if (ex.get("refused") or {}) != {"refused-c": "reconstruction gap"} or (out / "units" / "refused-c.json.gz").exists():
        bad.append(f"the refused unit: exit marker refused {ex.get('refused')}")
    _fail("Q2", bad, 9, "worker inputs that are not the public input alone")


# ------------------------------------------------------------------------------------------------ Q8: units and D
def _frames(per_rule: int = 80, shared: bool = False, rules_: tuple = ("K1", "K2", "K9")) -> dict:
    """Synthetic allocation frames. Default: every unit its own deal, so the work-unit count of an allocation is its
    selected unit count. `shared`: clear units share deals with each other and with the loss units (anchor reuse)."""
    frames = {}
    for r_i, r in enumerate(rules_):
        loss, clear = [], []
        for n in range(per_rule):
            copy_ = 1 + n % 3
            cell = 18 + n % 6
            ld = 100000 + 1000 * r_i + n
            loss.append(alloc.Unit(r, copy_, ld, alloc.cell_name(cell), "loss", 2.0 if n % 4 else 1.0))
            cd = ld if shared else 200000 + 1000 * r_i + n
            clear.append(alloc.Unit(r, copy_, cd, alloc.cell_name(max(cell - 1, 18)), "clear", 2.0))
            if shared:
                clear.append(alloc.Unit(r, copy_, cd, alloc.cell_name(max(cell - 2, 18)), "clear", 2.0))
        frames[r] = alloc.RuleFrames(loss=loss, clear=clear, winner=[])
    return frames


def _ref_work_units(a) -> list[tuple]:
    groups: dict = {}
    for (rule, _, _), st in a.strata.items():
        for u in st.selected:
            groups.setdefault((u.rule, u.copy, u.deal), []).append(u)
    out = [(min(u.hash for u in us), alloc.rule_order(k[0]), k, sorted(u.key for u in us)) for k, us in groups.items()]
    return sorted(out)


def test_q8_work_units_group_anchors_in_cross_rule_hash_order():
    """Q8 (A4 item 8): `work_units` gives one unit per rule and anchor (copy, deal) holding a selected unit of either
    label (a shared anchor reused across its targets and labels; two rules at one anchor are two units), ordered by
    the smallest selected unit hash across all rules; the timing batch is its first 20."""
    d = _need("Q8", "round32_p2_dispatch", "work_units")
    bad, n = [], 0
    for name, frames in (("separate deals", _frames()), ("shared anchors", _frames(per_rule=40, shared=True)),
                         ("two rules, same deals", {**_frames(rules_=("K1",), shared=True),
                                                    "K4": alloc.RuleFrames(
                                                        loss=[dataclasses.replace(u, rule="K4") for u in
                                                              _frames(rules_=("K1",), shared=True)["K1"].loss],
                                                        clear=[dataclasses.replace(u, rule="K4") for u in
                                                               _frames(rules_=("K1",), shared=True)["K1"].clear],
                                                        winner=[])})):
        for cap in (600, 37):
            a = alloc.allocate(frames, cap, cap)
            want = [(k, keys) for _, _, k, keys in _ref_work_units(a)]
            got = d.work_units(a)
            n += 1
            have = [((w["rule"], int(w["copy"]), int(w["deal"])), sorted(w["units"])) for w in got]
            if have != want:
                bad.append(f"{name} cap {cap}: {len(have)} units, first {have[:2]}; reference {len(want)}, "
                           f"first {want[:2]}")
    _fail("Q8", bad, n, "allocations whose work units or their order differ from A4 item 8")


def _receipt(n: int = 20, wall: float = 100.0, active: float = 700.0, workers: int = 8) -> dict:
    per = {f"u{i:02d}": active / n for i in range(n)}
    return {"complete": True, "D": 32, "banks": ["A", "B"], "workers": workers, "host": "timing-host",
            "units": list(per), "active_seconds": per, "sum_active_seconds": active, "wall_seconds": wall}


def test_q8_choose_D_at_every_boundary():
    """Q8 (plan 6.6, A6 2 and 4): the forecast is mean active seconds per timing unit x D/32 x the allocated work-unit
    count / workers x (wall x workers / summed active), so D is the largest of 256, 128, 64, 32 whose forecast is at
    most 0.8 x the remaining cap. At equality (exact binary values, so every arrangement of the formula is exact) D
    fits; just below and just above each boundary, for three worker counts and active totals. The result carries the
    receipt's worker count and host."""
    d = _need("Q8", "round32_p2_dispatch", "choose_D")
    frames = _frames()
    N = len(_ref_work_units(alloc.allocate(frames)))
    bad, n = [], 0

    def check(tag, rec, cap, want, f_want):
        nonlocal n
        got = d.choose_D(copy.deepcopy(rec), cap, rec["workers"], frames=frames)
        n += 1
        if want is None:
            if got["D"] != 32 or got["loss_cap"] >= 600:
                bad.append(f"{tag}: got D {got['D']} caps {got['loss_cap']} (want a shrink)")
        elif got["D"] != want or (got["loss_cap"], got["clear_cap"]) != (600, 600) or got["shortfall"]:
            bad.append(f"{tag}: got {got['D']}, caps {got['loss_cap']}, {got['clear_cap']}; want D={want} at the full "
                       "caps")
        elif abs(float(got["forecast_seconds"]) - f_want) > 1e-9 * f_want:
            bad.append(f"{tag}: forecast {got['forecast_seconds']}, want {f_want}")
        elif got["work_units"] != N or got.get("workers") != rec["workers"] or got.get("host") != rec["host"]:
            bad.append(f"{tag}: work_units {got['work_units']} (allocation {N}), workers {got.get('workers')}, "
                       f"host {got.get('host')!r}")
    for workers, active in ((8, 700.0), (12, 2000.0), (3, 90.0)):
        rec = _receipt(wall=100.0, active=active, workers=workers)
        for D in (256, 128, 64, 32):
            f = 100.0 * D / 32 * N / 20
            check(f"W={workers} D={D} fits", rec, f / 0.8 * 1.001, D, f)
            check(f"W={workers} D={D} misses", rec, f / 0.8 * 0.999, D // 2 if D > 32 else None,
                  100.0 * (D // 2) / 32 * N / 20)
    rec = _receipt(n=16, wall=64.0, active=512.0, workers=8)          # forecast(D) = 4 N D / 32, all exact
    for D in (256, 128, 64, 32):
        f = 64.0 * D / 32 * N / 16
        cap = 5.0 * N * D / 32                                         # 0.8 x cap == f exactly
        assert 0.8 * cap == f and f / 0.8 == cap and 5 * f == 4 * cap, "Q8 test construction: inexact equality"
        check(f"equality D={D}", rec, cap, D, f)
    _fail("Q8", bad, n, "receipts where D does not follow plan 6.6 and A6 2")


def test_q8_choose_D_shrinks_to_the_largest_fitting_cap_or_reports_a_shortfall():
    """Q8 (A6 3, 18): when D = 32 does not fit, the caps 599 down to 1 are tried in turn and the first allocation with
    a work unit whose D = 32 forecast fits is taken, both caps c (targets c in 97, 110, 233, where floor(600 x c / 600)
    != c in floating point). The forecast counts every allocated work unit and keeps the receipt's timing list (its
    unit count), and the receipt is unchanged. When no cap fits, the result is a shortfall with D None."""
    d = _need("Q8", "round32_p2_dispatch", "choose_D")
    frames = _frames()
    rec = _receipt()
    keep = copy.deepcopy(rec)
    count = {c: len(_ref_work_units(alloc.allocate(frames, c, c))) for c in range(1, 600)}
    bad, n = [], 0
    for target in (97, 110, 233):
        if count[target + 1] == count[target]:
            raise AssertionError(f"Q8 test construction: the work-unit count is flat at cap {target}")
        f_t, f_next = 100.0 * count[target] / 20, 100.0 * count[target + 1] / 20
        cap = (f_t + f_next) / 2 / 0.8
        want = next(c for c in range(599, 0, -1) if count[c] >= 1 and 100.0 * count[c] / 20 <= 0.8 * cap)
        got = d.choose_D(rec, cap, 8, frames=frames)
        n += 1
        if (got["D"], got["loss_cap"], got["clear_cap"], got["shortfall"]) != (32, want, want, False):
            bad.append(f"target {want}: got D {got['D']}, caps {got['loss_cap']}/{got['clear_cap']}, "
                       f"shortfall {got['shortfall']}")
        elif got["work_units"] != count[want] or abs(float(got["forecast_seconds"]) - 100.0 * count[want] / 20) > 1e-6:
            bad.append(f"target {want}: work_units {got['work_units']} (want {count[want]}), forecast "
                       f"{got['forecast_seconds']} (want {100.0 * count[want] / 20})")
        if rec != keep:
            bad.append(f"target {want}: choose_D changed the receipt")
    got = d.choose_D(rec, 100.0 * count[1] / 20 / 0.8 * 0.5, 8, frames=frames)
    n += 1
    if got["D"] is not None or not got["shortfall"]:
        bad.append(f"no cap fits: got D {got['D']}, shortfall {got['shortfall']}")
    _fail("Q8", bad, n, "shrink or shortfall results that differ from A6 3")


def test_q8_choose_D_requires_a_complete_bound_receipt_with_measured_time():
    """Q8 (A6 18): an incomplete receipt, zero, negative or infinite active or wall seconds, no timed unit, a timed
    unit without active seconds, D other than 32, banks other than A and B, a scoring worker count other than the
    receipt's, or a missing field raises ValueError before any D is set."""
    d = _need("Q8", "round32_p2_dispatch", "choose_D")
    frames = _frames()
    good = _receipt()
    cases = {"incomplete": ({**good, "complete": False}, 8), "zero active": ({**good, "sum_active_seconds": 0.0}, 8),
             "negative wall": ({**good, "wall_seconds": -1.0}, 8), "zero wall": ({**good, "wall_seconds": 0.0}, 8),
             "infinite wall": ({**good, "wall_seconds": float("inf")}, 8),
             "no units": ({**good, "units": [], "active_seconds": {}}, 8),
             "a unit without active seconds": ({**good, "units": good["units"] + ["u99"]}, 8),
             "timed at D 16": ({**good, "D": 16}, 8), "one bank": ({**good, "banks": ["A"]}, 8),
             "scoring workers differ": (good, 12)}
    for k in good:
        cases[f"missing {k}"] = ({x: v for x, v in good.items() if x != k}, 8)
    bad = []
    for name, (rec, workers) in cases.items():
        try:
            got = d.choose_D(copy.deepcopy(rec), 1e9, workers, frames=frames)
            bad.append(f"{name}: accepted (D {got.get('D') if isinstance(got, dict) else got})")
        except ValueError:
            pass
        except Exception as e:  # noqa: BLE001
            bad.append(f"{name}: raised {type(e).__name__}, not ValueError")
    _fail("Q8", bad, len(cases), "receipts accepted without a complete bound measurement")


# ------------------------------------------------------------------------------------------------ Q8: the join
def test_q8_prepare_gates_every_anchor_and_holds_the_m2_ruling():
    """Q8 (A6 12): with a passing replay gate, `prepare` returns the worker input for a clean kind (a) exit and kind (b)
    point, with the archived RR78 visit facts (count k, next decision, legs) in the descriptor and the rule's candidate;
    it returns "reconstruction gap" and no input when the firing record is absent, when the firing's evaluation names
    another decision row, or when an exact hidden field differs (the scorability checker gates every anchor). With a
    failed or incomplete replay gate, both anchors (a recorded reroll, then adapter decisions) are "control lacks
    RR78" (plan 6.2)."""
    d = _need("Q8", "round32_p2_dispatch", "prepare")
    _need_dev()
    docs, key, deal, nev = _capture_docs()
    rows = docs["records"]["decisions"]
    firing = docs["records"]["rr_firings"][0]
    rule = _selecting_rule(docs, rows[0])
    assert rule and nev >= 2, "Q8 test construction: no selecting rule or no kind (b) row"
    bad, n = [], 0
    for k in (0, 1):
        row = rows[firing["evals"][k]["decision_row"]]
        got = d.prepare(rule, copy.deepcopy(docs), _first(row), "pass")
        n += 1
        if not got["ok"]:
            bad.append(f"k={k}: refused ({got['reason']})")
            continue
        desc = got["descriptor"]
        ev = firing["evals"][k]
        want_rr = {"rerolls": k, "next": ev["next"], "sell_sid": None, "buy_sid": None}
        if desc.get("rr78") != want_rr or desc.get("kind") != ("a" if k == 0 else "b") or \
                desc.get("visit") != firing["visit"] or desc.get("rule") != rule:
            bad.append(f"k={k}: descriptor {json.dumps({x: desc.get(x) for x in ('kind', 'visit', 'rule', 'rr78')})}")
        pub, _ = rc.record_state(docs["public"], docs["hidden"], int(row["public_ref"]))
        ev_rule = rules.evaluate(rule, row, pub)
        if (desc.get("candidate") or {}).get("entity_sid") != ev_rule.offer:
            bad.append(f"k={k}: candidate {desc.get('candidate')}, {rule} selects offer {ev_rule.offer}")
        if rc.canon(got["public"]) != rc.canon(pub):
            bad.append(f"k={k}: the public part is not the anchor's record")
        try:
            pm.check_descriptor(desc)
        except Exception as e:  # noqa: BLE001
            bad.append(f"k={k}: the descriptor fails the A4 item 9 allowlist ({e})")

    def no_firing(x):
        x["records"]["rr_firings"] = []

    def other_row(x):
        f = x["records"]["rr_firings"][0]
        f["evals"][0]["decision_row"], f["evals"][1]["decision_row"] = f["evals"][1]["decision_row"], \
            f["evals"][0]["decision_row"]

    def exact_field(x):
        ref = int(rows[0]["public_ref"])
        parts = x["hidden"]["records"][ref]["parts"]["tree"]
        game = copy.deepcopy(x["hidden"]["blobs"][parts["game"]])
        game["joker_slots"] = int(game["joker_slots"]) + 1
        h = rc.sha(game)
        x["hidden"]["blobs"][h] = game
        parts["game"] = h
    for name, fn, ks in (("firing record absent", no_firing, (0, 1)), ("evaluation names another row", other_row, (0,)),
                         ("exact hidden field differs", exact_field, (0,))):
        for k in ks:
            x = copy.deepcopy(docs)
            fn(x)
            row = rows[firing["evals"][k]["decision_row"]]
            got = d.prepare(rule, x, _first(row), "pass")
            n += 1
            if got["ok"] or got["reason"] != "reconstruction gap" or got["public"] is not None or \
                    got["descriptor"] is not None:
                bad.append(f"{name} at k={k}: ok {got['ok']}, reason {got['reason']!r}")
    assert firing["evals"][0]["next"] == "reroll", "Q8 test construction: the firing does not reroll"
    for verdict in ("fail", "incomplete"):
        for k in (0, 1):
            row = rows[firing["evals"][k]["decision_row"]]
            got = d.prepare(rule, copy.deepcopy(docs), _first(row), verdict)
            n += 1
            if got["ok"] or got["reason"] != "control lacks RR78" or got["public"] is not None or \
                    got["descriptor"] is not None:
                bad.append(f"replay gate {verdict} at k={k}: ok {got['ok']}, reason {got['reason']!r}")
    _fail("Q8", bad, n, "anchors joined or gated against the M2 ruling")


# ------------------------------------------------------------------------------------------------ Q8: the CLI
def test_q8_timing_mode_withholds_outcomes_and_writes_a_bound_receipt(monkeypatch, tmp_path, capfd):
    """Q8 (A4 item 8, A6 15, 17-18): timing mode plays its units (here all 3) at D = 32 with both banks, writes no
    outcome to stdout, stderr or any file under OUT, and writes a complete receipt bound to the list, host, worker
    count and settings (units in order, per-unit and summed active seconds, batch wall seconds), a worker row per
    worker, one timing row in the launch ledger and an exit marker; its workers are denied the units file and OUT.
    The timing charge spends the hard cap of a later run on the same ledger but not that run's 1.5 x forecast limit.
    A timing launch cut by the cap leaves no complete receipt."""
    d = _need("Q8", "round32_p2_dispatch", "main", "worker_argv")
    _need_dev()
    units = _units(["t-one", "t-two", "t-three"])
    out, spawns, wall, paths = _cli(d, monkeypatch, tmp_path, "timing", units, workers=3)
    cap = capfd.readouterr()
    bad = []
    for word in OUTCOMES:
        if word in cap.out or word in cap.err:
            bad.append(f"an outcome ({word!r}) reached stdout or stderr")
        for p in out.rglob("*"):
            if p.is_file() and word.encode() in p.read_bytes():
                bad.append(f"an outcome ({word!r}) is in {p.relative_to(out)}")
    rec = json.loads((out / "timing_receipt.json").read_text()) if (out / "timing_receipt.json").exists() else {}
    order = [u["unit"] for u in sorted(units, key=lambda u: (u["hash"], alloc.rule_order(u["rule"])))]
    if not rec.get("complete") or rec.get("D") != 32 or rec.get("workers") != 3 or rec.get("units") != order or \
            rec.get("banks") != ["A", "B"] or rec.get("host") != socket.gethostname():
        bad.append(f"receipt {json.dumps({k: rec.get(k) for k in ('complete', 'D', 'workers', 'units', 'banks', 'host')})}")
    elif sorted(rec["active_seconds"]) != sorted(order) or \
            abs(sum(rec["active_seconds"].values()) - rec["sum_active_seconds"]) > 1e-6 or \
            not 0 < rec["wall_seconds"] <= wall + 1 or rec["sum_active_seconds"] <= 0:
        bad.append("receipt times are inconsistent")
    if sorted(json.loads(s["stdin"])["D"] for s in spawns) != [32, 32, 32]:
        bad.append(f"timing workers did not play D = 32: {[json.loads(s['stdin']).get('D') for s in spawns]}")
    if len(_jsonl(out / "workers.jsonl")) != 3:
        bad.append(f"{len(_jsonl(out / 'workers.jsonl'))} worker rows for 3 workers")
    led = _jsonl(paths["ledger"])
    if len(led) != 1 or led[0].get("mode") != "timing" or not 0 < float(led[0].get("wall_seconds", 0)) <= wall + 1:
        bad.append(f"launch ledger {led}")
    ex = _exit(out)
    if ex.get("mode") != "timing" or ex.get("status") != "complete":
        bad.append(f"exit marker {ex}")
    for s in spawns:
        for root in (paths["units"], str(out)):
            if not _has_deny(s["argv"], root):
                bad.append(f"a timing worker was spawned without --deny {root}")
    T = sum(float(r.get("wall_seconds", 0)) for r in led)
    if T > 0:                                        # A6 17: timing launches spend the same hard cap
        o2, sp2, _, _ = _cli(d, monkeypatch, tmp_path, "run", _units(["after-t"], instant=True), workers=1,
                             cap=0.9 * T, out=tmp_path / "OUT-after", ledger=paths["ledger"])
        if sp2 or _exit(o2).get("status") != "capped":
            bad.append(f"a run whose cap the timing launch spent: {len(sp2)} spawns, marker {_exit(o2)}")
        o3, sp3, _, _ = _cli(d, monkeypatch, tmp_path, "run", _units(["after-u"], instant=True), workers=1,
                             cap=3600.0, forecast=0.4 * T, out=tmp_path / "OUT-after2", ledger=paths["ledger"])
        if len(sp3) != 1 or _exit(o3).get("status") != "complete":
            bad.append(f"timing rows counted toward the 1.5 x forecast limit: {len(sp3)} spawns, marker {_exit(o3)}")
    o4, _, _, _ = _cli(d, monkeypatch, tmp_path, "timing", _units(["t-slow"], slow="t-slow"), workers=1, cap=3.0,
                       out=tmp_path / "OUT-cut", ledger=tmp_path / "ledger-cut.jsonl")
    r4 = o4 / "timing_receipt.json"
    if (r4.exists() and json.loads(r4.read_text()).get("complete")) or _exit(o4).get("status") != "capped":
        bad.append(f"an interrupted timing launch left a complete receipt or marker {_exit(o4)}")
    _fail("Q8", bad, 14, "timing-mode outputs that leak outcomes or lack the bound receipt")


def test_q8_timing_list_is_the_first_20_units_that_pass_prepare(monkeypatch, tmp_path):
    """Q8 (A6 18): of 24 units, three of the first 20 by hash refused by `prepare` and two sharing a hash (K9 listed
    before K2), the timing list is the first 20 that pass, by hash then numeric rule id: exactly those are spawned and
    the receipt lists them in that order. With no unit passing, timing spawns nothing and reports a shortfall."""
    d = _need("Q8", "round32_p2_dispatch", "main", "worker_argv")
    _need_dev()
    names = [f"tl-{i:02d}" for i in range(24)]
    units = _units(names, instant=True)
    for k, u in enumerate(units):
        u["descriptor"]["token"] = f"tok-tl-{k:02d}"
    order = sorted(units, key=lambda u: u["hash"])
    order[5]["hash"] = order[4]["hash"]
    order[4]["rule"], order[5]["rule"] = "K9", "K2"
    for u in (order[1], order[8], order[13]):
        u.update(ok=False, reason="reconstruction gap", public=None, descriptor=None)
    want = [u["unit"] for u in sorted(units, key=lambda u: (u["hash"], alloc.rule_order(u["rule"]))) if u["ok"]][:20]
    assert want.index(order[5]["unit"]) < want.index(order[4]["unit"]), "Q8 test construction: tie order"
    random.Random(7).shuffle(units)
    out, spawns, _, _ = _cli(d, monkeypatch, tmp_path, "timing", units, workers=4)
    bad = []
    by_tok = {u["descriptor"]["token"]: u["unit"] for u in units if u["ok"]}
    got = sorted(by_tok.get(json.loads(s["stdin"])["descriptor"]["token"], "?") for s in spawns)
    if got != sorted(want):
        bad.append(f"spawned {len(got)} units {got[:4]}...; the first 20 passing units are {sorted(want)[:4]}...")
    rec = json.loads((out / "timing_receipt.json").read_text()) if (out / "timing_receipt.json").exists() else {}
    if rec.get("units") != want or not rec.get("complete"):
        bad.append(f"receipt units {rec.get('units')}, want {want}")
    none = [_refused(f"tz-{i}") for i in range(3)]
    out2, sp2, _, _ = _cli(d, monkeypatch, tmp_path, "timing", none, workers=2, out=tmp_path / "OUT2")
    rec2 = out2 / "timing_receipt.json"
    if sp2 or _exit(out2).get("status") != "shortfall" or (rec2.exists() and json.loads(rec2.read_text()).get("complete")):
        bad.append(f"no passing unit: {len(sp2)} spawns, exit marker {_exit(out2)}")
    _fail("Q8", bad, 3, "timing lists that are not the first 20 units passing prepare")


def test_q8_cap_kills_in_flight_work_and_a_spent_ledger_dispatches_nothing(monkeypatch, tmp_path):
    """Q8 (plan 9, A6 17): with two workers and a hard cap shorter than the slow unit, the dispatcher finishes the
    cheap unit, kills the slow one in flight (its process is gone, no output, the unit missing) and writes a capped exit
    marker; the launch ledger charges the launch its wall seconds from first spawn to last end (about the cap). A
    second launch on the same ledger and cap, whose remaining cap the first launch spent, dispatches nothing."""
    d = _need("Q8", "round32_p2_dispatch", "main", "worker_argv")
    _need_dev()
    units = _units(["fast-one", "slow-two"], slow="slow-two")
    t_fast = _time_unit(d, monkeypatch, tmp_path, units[0])
    cap1 = t_fast + 6.0
    out, sp1, wall1, paths = _cli(d, monkeypatch, tmp_path, "run", units, workers=2, cap=cap1)
    bad = []
    ex1 = _exit(out)
    done = lambda u: (out / "units" / f"{u}.json.gz").exists()        # noqa: E731
    if ex1.get("status") != "capped" or "slow-two" not in (ex1.get("missing") or []):
        bad.append(f"first launch exit marker {ex1}")
    if not done("fast-one") or done("slow-two"):
        bad.append(f"first launch outputs: fast-one {done('fast-one')}, slow-two {done('slow-two')}")
    for s in sp1:
        if _alive(s["pid"]):
            bad.append(f"worker {s['pid']} is still running after the cap")
    led = [r for r in _jsonl(paths["ledger"]) if r.get("mode") == "run"]     # r2 ruling 1: run-mode rows only
    charged = sum(float(r["wall_seconds"]) for r in led)
    if len(led) != 1 or not cap1 - 1.0 <= charged <= cap1 + 5.0 or wall1 > cap1 + 10:
        bad.append(f"first launch: {len(led)} ledger rows charging {charged:.1f} s for a cap of {cap1:.1f} s "
                   f"(wall {wall1:.1f} s)")
    first_bytes = (out / "units" / "fast-one.json.gz").read_bytes() if done("fast-one") else b""
    _, sp2, _, _ = _cli(d, monkeypatch, tmp_path, "run", units, workers=2, cap=cap1, out=out, ledger=paths["ledger"])
    ex2 = _exit(out)
    if sp2 or ex2.get("status") != "capped" or "slow-two" not in (ex2.get("missing") or []):
        bad.append(f"a launch past the ledger's cap spawned {len(sp2)} workers, marker {ex2}")
    if done("fast-one") and (out / "units" / "fast-one.json.gz").read_bytes() != first_bytes:
        bad.append("the second launch rewrote a finished unit")
    _fail("Q8", bad, 7, "cap and kill behaviour that differs from plan 9 and A6 17")


def _time_unit(d, monkeypatch, tmp_path, unit: dict) -> float:
    """Wall seconds of one cheap unit run alone (sizes a cap), on its own ledger and OUT."""
    tag = time.monotonic_ns()
    out, _, wall, _ = _cli(d, monkeypatch, tmp_path, "run", [dict(unit, unit="probe")], workers=1,
                           out=tmp_path / f"OUT-probe-{tag}", ledger=tmp_path / f"ledger-probe-{tag}.jsonl")
    return wall


def test_q8_the_cap_counts_launch_wall_seconds_not_summed_worker_seconds(monkeypatch, tmp_path):
    """Q8 (A6 17): three cheap units on three workers charge the launch its wall seconds (one ledger row, at most the
    launch's wall), while the worker rows record each worker's active seconds. A second launch whose cap leaves room
    for one unit after the launch charges, but not after the summed worker seconds, still runs its unit."""
    d = _need("Q8", "round32_p2_dispatch", "main", "worker_argv")
    _need_dev()
    out, _, wall, paths = _cli(d, monkeypatch, tmp_path, "run", _units(["par-a", "par-b", "par-c"]), workers=3)
    led = [r for r in _jsonl(paths["ledger"]) if r.get("mode") == "run"]     # r2 ruling 1: run-mode rows only
    rows = _jsonl(out / "workers.jsonl")
    L = sum(float(r["wall_seconds"]) for r in led)
    A_ = sum(float(r["active_seconds"]) for r in rows)
    bad = []
    if len(led) != 1 or not 0 < L <= wall + 1 or len(rows) != 3 or not all(r.get("pid") for r in rows):
        bad.append(f"ledger {led}, {len(rows)} worker rows (wall {wall:.1f} s)")
        _fail("Q8", bad, 2, "launch charges that are not launch wall seconds")
    if A_ < 1.8 * L:
        raise AssertionError(f"Q8 test construction: three workers did not overlap (summed {A_:.1f} s, launch {L:.1f} s)")
    cap = L + 0.9 * (A_ - L)
    out2, sp2, _, _ = _cli(d, monkeypatch, tmp_path, "run", _units(["par-d"]), workers=1, cap=cap,
                           out=tmp_path / "OUT2", ledger=paths["ledger"])
    if len(sp2) != 1 or _exit(out2).get("status") != "complete":
        bad.append(f"a cap of {cap:.1f} s after a {L:.1f} s launch (workers summed {A_:.1f} s): {len(sp2)} spawns, "
                   f"marker {_exit(out2)}")
    _fail("Q8", bad, 2, "launch charges that are not launch wall seconds")


_DISPATCH_CHILD = ("import sys; sys.path.insert(0, sys.argv[1]); import round32_p2_dispatch as d; "
                   "sys.exit(d.main(sys.argv[2:]) or 0)")


def test_q8_resume_reuses_finished_units_only_under_the_same_binding(monkeypatch, tmp_path):
    """Q8 (A6 17, 20): a run interrupted by SIGTERM after its first unit kills the worker in flight, charges the launch
    and exits "interrupted". A resume with the same units, allocation log and cap spawns workers only for the
    unfinished units, leaves the finished file unchanged and completes. A rerun with another D, another unit input, or
    a worker count or host other than the allocation log's is refused: no worker, no unit file changed. The
    interrupted launch's charge spends the cap of a later launch on the same ledger."""
    d = _need("Q8", "round32_p2_dispatch", "main", "worker_argv")
    _need_dev()
    units = _units(["res-one", "res-two", "res-three"])
    out, led = tmp_path / "OUT", tmp_path / "ledger.jsonl"
    uf, dl = tmp_path / "units-first.json", tmp_path / "dlog-first.json"
    dlog = {"D": 32, "loss_cap": 600, "clear_cap": 600, "work_units": 3, "forecast_seconds": 1e9, "shortfall": False,
            "workers": 1, "host": socket.gethostname()}
    units, bound, hard = _genuine_run_inputs(dlog, units, led, 3600.0)          # r2 ruling 1: a genuine D log
    uf.write_text(json.dumps(units))
    dl.write_text(json.dumps(bound))
    argv = ["run", "--units", str(uf), "--out", str(out), "--ledger", str(led), "--workers", "1", "--cap-seconds",
            repr(hard), "--d-log", str(dl), *_campaign_argv(led)]          # r3 fix ruling 2: the campaign pin
    p = subprocess.Popen([sys.executable, "-c", _DISPATCH_CHILD, str(ROOT / "scripts"), *argv])
    t0 = time.monotonic()
    while not list((out / "units").glob("*.json.gz")) and p.poll() is None and time.monotonic() - t0 < 600:
        time.sleep(0.05)
    p.send_signal(signal.SIGTERM)
    p.wait(timeout=120)
    first = {f.name: f.read_bytes() for f in (out / "units").glob("*.json.gz")}
    if not first or len(first) == 3:
        raise AssertionError(f"Q8 test construction: {len(first)} of 3 units finished before the interruption")
    bad = []
    if _exit(out).get("status") != "interrupted":
        bad.append(f"interrupted run's exit marker {_exit(out)}")
    if any(_alive(int(r["pid"])) for r in _jsonl(out / "workers.jsonl") if r.get("pid")):
        bad.append("a worker outlived the interruption")
    runs = [r for r in _jsonl(led) if r.get("mode") == "run"]                 # r2 ruling 1: run-mode rows only
    if len(runs) != 1 or float(runs[0].get("wall_seconds", 0)) <= 0:
        bad.append(f"the interrupted launch is not charged: ledger {_jsonl(led)}")
    _, sp, _, _ = _cli(d, monkeypatch, tmp_path, "run", units, workers=1, cap=3600, out=out, ledger=led, dlog=dlog)
    toks = sorted(json.loads(s["stdin"])["descriptor"]["token"] for s in sp)
    want = sorted(u["descriptor"]["token"] for u in units if f"{u['unit']}.json.gz" not in first)
    if toks != want:
        bad.append(f"resume spawned {toks}, want only the unfinished {want}")
    if any((out / "units" / name).read_bytes() != b for name, b in first.items()) or _exit(out).get("status") != "complete":
        bad.append(f"resume rewrote a finished unit or did not complete ({_exit(out)})")
    after = {f.name: f.read_bytes() for f in (out / "units").glob("*.json.gz")}
    changed = copy.deepcopy(units)
    changed[1]["public"]["game/dollars"] = int(changed[1]["public"]["game/dollars"]) + 1
    for name, kw in (("another D", {"units": units, "dlog": {**dlog, "D": 16}}),
                     ("another unit input", {"units": changed, "dlog": dlog}),
                     ("a worker count other than the allocation log's", {"units": units, "dlog": dlog, "workers": 2}),
                     ("a host other than the allocation log's", {"units": units, "dlog": {**dlog, "host": "other-host"}})):
        _, sp3, _, _ = _cli(d, monkeypatch, tmp_path, "run", kw["units"], workers=kw.get("workers", 1), cap=3600,
                            out=out, ledger=led, dlog=kw["dlog"])
        now = {f.name: f.read_bytes() for f in (out / "units").glob("*.json.gz")}
        if sp3 or now != after or _exit(out).get("status") != "refused":
            bad.append(f"{name}: {len(sp3)} spawns, unit files changed {now != after}, marker {_exit(out)}")
    runs = [r for r in _jsonl(led) if r.get("mode") == "run"]                 # r2 ruling 1: run-mode rows only
    charge = float(runs[0].get("wall_seconds", 0)) if runs else 0.0
    o5, sp5, _, _ = _cli(d, monkeypatch, tmp_path, "run", _units(["res-late"], instant=True), workers=1,
                         cap=0.9 * charge, out=tmp_path / "OUT-late", ledger=led)
    if sp5 or _exit(o5).get("status") != "capped":
        bad.append(f"a run whose cap the interrupted launch spent: {len(sp5)} spawns, marker {_exit(o5)}")
    _fail("Q8", bad, 10, "resume behaviour that differs from A6 17 and 20")


def test_q8_an_isolation_failure_stops_phase_2(monkeypatch, tmp_path):
    """Q8 (A6 20): a worker that ends on an isolation AssertionError stops Phase 2: the other worker in flight is
    killed, no further unit is dispatched, no unit file is written and the exit status is "failed"."""
    d = _need("Q8", "round32_p2_dispatch", "main", "worker_argv")
    _need_dev()
    units = _units(["iso-a", "iso-b", "iso-c", "iso-d"])
    units[0]["descriptor"]["token"] = "tok-isofail"
    for k, u in enumerate(units):
        u["hash"] = f"{k:064x}"
    out, sp, _, _ = _cli(d, monkeypatch, tmp_path, "run", units, workers=2)
    bad = []
    toks = [json.loads(s["stdin"])["descriptor"]["token"] for s in sp]
    if "tok-isofail" not in toks or len(sp) > 2:
        bad.append(f"spawned {toks} (the failing unit, at most one other in flight)")
    if any(_alive(s["pid"]) for s in sp) or list((out / "units").glob("*.json.gz")) or \
            list((out / "units").glob("*.json")):
        bad.append("a worker outlived the failure or a unit file was written")
    if _exit(out).get("status") != "failed":
        bad.append(f"exit marker {_exit(out)}")
    _fail("Q8", bad, 3, "isolation failures that did not stop Phase 2")


def test_q8_dispatch_stops_at_one_and_a_half_times_the_forecast(monkeypatch, tmp_path):
    """Q8 (plan 9, A6 17): with an allocation-log forecast whose 1.5x is far below the hard cap, a run of a slow unit is
    stopped at 1.5 x the forecast: the worker is killed, the unit is missing, the exit marker says capped."""
    d = _need("Q8", "round32_p2_dispatch", "main", "worker_argv")
    _need_dev()
    units = _units(["slow-only"], slow="slow-only")
    out, sp, wall, _ = _cli(d, monkeypatch, tmp_path, "run", units, workers=1, cap=3600.0, forecast=3.0)
    ex = _exit(out)
    bad = []
    if ex.get("status") != "capped" or "slow-only" not in (ex.get("missing") or []) or \
            (out / "units" / "slow-only.json.gz").exists() or (out / "units" / "slow-only.json").exists():
        bad.append(f"exit marker {ex}")
    if wall > 4.5 + 10 or any(_alive(s["pid"]) for s in sp):
        bad.append(f"the run lasted {wall:.1f} s or left a worker running")
    _fail("Q8", bad, 2, "runs not stopped at 1.5 x the forecast")
