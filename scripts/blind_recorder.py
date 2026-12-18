"""shop06 G1: the per-blind recorder (notes/decisions/shop06_plan.md section 2). Passive: it reads the state after each
step and passes every call through unchanged (the identity gate plays the same games with it on and off).

Three streams per game, cleared at every `reset` (the caller collects them after each game):

- `blinds`: one row per blind entered. Identity **latched at entry** (the first decision state in `selecting_hand`
  with no blind open): `ante` (`round_resets.ante`), `slot` (`game.blind_on_deck`: Small / Big / Boss),
  `blind_index` = 3 x (ante - 1) + slot number (Small 1, Big 2, Boss 3; Ante 8's Boss is 24), the blind's `blind_key`,
  `boss` flag and `target` (`blind.chips`), plus money, hands and discards at entry and the ordered entry board.
  End values are read **in the same step that ends the blind**, before any CashOut (CashOut resets hands, discards and
  chips, and pays the round's money; a beaten Boss has already queued the ante increment, which is why the identity is
  latched): `chips` (`game.chips`), `hands_played` / `hands_left`, `discards_used` / `discards_left`
  (`current_round`), `dollars_end` (before the cash-out payout), the ordered end board, `end_phase`, and `outcome`:
  - `beaten`: the step left `selecting_hand` for anything but `game_over` (the predicate `RunWrapper` counts
    `run/blinds_beaten` with), or the run was won (`info["run/won"]`, never the snapshot's raw flag). A joker that
    saves the run (Mr. Bones) gives a beaten blind with chips below the target;
  - `lost`: the episode terminated inside the blind without a win;
  - `truncated`: the step cap (600) cut the episode inside the blind;
  - `dead_end`: `RunWrapper` ended the episode because no legal action existed (`info["run/dead_end"]`; no engine
    step, the state is the previous one).
- `hands`: one row per executed PlayHand, read from the snapshot section `last_score` right after that step only
  (it persists between steps): `hand_type`, `chips`, `mult`, `total`, `debuffed`; `null` = 1 when the engine left no
  score (the row is still written).
- `game_end`: one row per game: `outcome` (won / lost / truncated / dead_end), `end_phase`, `ante`, whether a blind
  was open, the final ordered board and its keys (`keys`, compared with runs.csv `jokers_at_end`).

A board is the `jokers` area in order: per joker its `key` (center), `edition` type, `sell_cost`, `stickers` and the
full `ability` object exactly as the snapshot writes it (raw state, not a computed joker value). Reads go through
`rust_shop_state.snapshot_of` (the per-step memo `play_seed` shares) and, for a hand, the engine's one-section view;
neither replays nor draws a random number.
"""
from __future__ import annotations

import json
from typing import Any

import gymnasium as gym

VERSION = 1
PLAY_HAND = 0
PLAYING, GAME_OVER = "selecting_hand", "game_over"
SLOT_NUMBER = {"Small": 1, "Big": 2, "Boss": 3}
BLIND_COLUMNS = ("seed", "blind_no", "ante", "slot", "blind_index", "blind_key", "boss", "target", "entry_step",
                 "entry_dollars", "entry_hands_left", "entry_discards_left", "end_step", "outcome", "end_phase",
                 "chips", "target_end", "hands_played", "hands_left", "discards_used", "discards_left", "dollars_end",
                 "n_jokers_entry", "n_jokers_end", "entry_board", "end_board")
HAND_COLUMNS = ("seed", "blind_no", "ante", "slot", "blind_index", "step", "hand_no", "null", "hand_type", "chips",
                "mult", "total", "debuffed")
GAME_END_COLUMNS = ("seed", "outcome", "end_phase", "ante", "steps", "blind_open", "n_jokers", "keys", "board")
CONFIG = {"version": VERSION, "streams": ["blinds", "hands", "game_end"]}


def _edition(e: Any) -> str:
    if not e:
        return ""
    return str(e.get("type", "")) if isinstance(e, dict) else str(e)


def board(d: dict[str, Any]) -> list[dict[str, Any]]:
    """The ordered joker board of a `Game.to_dict()` snapshot."""
    return [{"key": c.get("center"), "edition": _edition(c.get("edition")),
             "sell_cost": (c.get("costs") or {}).get("sell_cost"), "stickers": c.get("stickers"),
             "ability": c.get("ability")} for c in (d.get("areas") or {}).get("jokers") or []]


def _dump(b: list[dict]) -> str:
    return json.dumps(b, sort_keys=True, separators=(",", ":"))


class BlindRecorder(gym.Wrapper):
    """The passive recorder (module docstring). `blinds`, `hands`, `game_end`: this game's rows."""

    def __init__(self, env: gym.Env) -> None:
        super().__init__(env)
        self.seed = None
        self._rw_cache = None
        self._clear()

    def _clear(self) -> None:
        self.blinds: list[dict] = []
        self.hands: list[dict] = []
        self.game_end: list[dict] = []
        self._open: dict | None = None
        self._prev_phase: str | None = None
        self._steps = 0
        self._hand_no = 0

    def action_masks(self):
        return self.env.action_masks()

    def _rw(self):
        rw = self._rw_cache
        if rw is None:
            from native_eval import run_of
            rw = self._rw_cache = run_of(self.env)
        return rw

    def _snap(self) -> dict[str, Any]:
        import rust_shop_state as rs3
        return rs3.snapshot_of(self._rw().cache).d

    def reset(self, **kw):
        out = self.env.reset(**kw)
        self.seed = kw.get("seed")
        self._clear()
        self._after(False, False, {})
        return out

    def step(self, action):
        rw = self._rw()
        table = rw.action_table
        t = int(table[int(action)].action_type) if int(action) < len(table) else -1
        obs, reward, term, trunc, info = self.env.step(action)
        self._steps += 1
        if t == PLAY_HAND and "run/dead_end" not in info:
            self._hand(rw)
        self._after(bool(term), bool(trunc), info)
        return obs, reward, term, trunc, info

    # ---- streams
    def _hand(self, rw) -> None:
        from native_eval import RunFace
        if isinstance(rw, RunFace):
            ls = self._snap()["sim"]["last_score"]
        else:
            ls = rw.cache.game.view("last_score")  # (jackdaw's decoded section: non-finite numbers as floats)
        o = self._open or {}
        self._hand_no += 1
        self.hands.append({"seed": self.seed, "blind_no": o.get("blind_no", 0), "ante": o.get("ante", ""),
                           "slot": o.get("slot", ""), "blind_index": o.get("blind_index", ""), "step": self._steps,
                           "hand_no": self._hand_no, "null": int(ls is None),
                           **{k: (ls or {}).get(k, "") for k in ("hand_type", "chips", "mult", "total", "debuffed")}})

    def _enter(self) -> None:
        d = self._snap()
        rr, g, cr, bl = d["round_resets"], d["game"], d["current_round"], d.get("blind") or {}
        ante, slot = int(rr["ante"]), g.get("blind_on_deck") or ""
        b = board(d)
        self._hand_no = 0
        self._open = {"seed": self.seed, "blind_no": len(self.blinds) + 1, "ante": ante, "slot": slot,
                      "blind_index": 3 * (ante - 1) + SLOT_NUMBER[slot] if slot in SLOT_NUMBER else -1,
                      "blind_key": bl.get("key", ""), "boss": bool(bl.get("boss", False)), "target": bl.get("chips"),
                      "entry_step": self._steps, "entry_dollars": g["dollars"], "entry_hands_left": cr["hands_left"],
                      "entry_discards_left": cr["discards_left"], "n_jokers_entry": len(b), "entry_board": _dump(b)}

    def _close(self, outcome: str, phase: str) -> None:
        d = self._snap()
        g, cr, bl = d["game"], d["current_round"], d.get("blind") or {}
        b = board(d)
        self.blinds.append({**self._open, "end_step": self._steps, "outcome": outcome, "end_phase": phase,
                            "chips": g["chips"], "target_end": bl.get("chips", ""), "hands_played": cr["hands_played"],
                            "hands_left": cr["hands_left"], "discards_used": cr["discards_used"],
                            "discards_left": cr["discards_left"], "dollars_end": g["dollars"], "n_jokers_end": len(b),
                            "end_board": _dump(b)})
        self._open = None

    def _after(self, term: bool, trunc: bool, info: dict) -> None:
        phase = self._rw()._phase()  # noqa: SLF001
        done = term or trunc
        dead = "run/dead_end" in info
        won = bool(info.get("run/won", False))
        if self._open is not None and not dead:
            if (self._prev_phase == PLAYING and phase not in (PLAYING, GAME_OVER)) or won:
                self._close("beaten", phase)
        if self._open is None and phase == PLAYING and not dead:
            self._enter()                            # also on a final step: a blind entered on the cap gets its row
        if self._open is not None and done:
            self._close("dead_end" if dead else "truncated" if (trunc and not term) else "lost", phase)
        if done:
            d = self._snap()
            b = board(d)
            last = self.blinds[-1] if self.blinds else None
            self.game_end.append({"seed": self.seed,
                                  "outcome": "won" if won else "dead_end" if dead else "truncated" if (trunc and not term) else "lost",
                                  "end_phase": phase, "ante": int(d["round_resets"]["ante"]), "steps": self._steps,
                                  "blind_open": int(last is not None and last["end_step"] == self._steps and last["outcome"] != "beaten"),
                                  "n_jokers": len(b), "keys": " ".join(x["key"] or "" for x in b), "board": _dump(b)})
        self._prev_phase = phase

    def streams(self) -> dict[str, list[dict]]:
        return {"blinds": list(self.blinds), "hands": list(self.hands), "game_end": list(self.game_end)}
