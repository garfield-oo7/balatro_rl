"""G9 whole-stack branch cases (plan.md 10.4, Sol build review r1 finding 1; piece W3).

Both routes run in one process, in lockstep, from one action chooser: the Python stack (`evaluate.make_env(...)` on this
checkout's scripts; shop03 = `shop_actions=True`) and `scripts/native_env.make_native_env(...)`. After every reset,
step and injection the script compares, inline and strictly, every observation key (dtype, shape, bytes), the
action mask, the action table, the reward, term, trunc, the info (recursive, with bool and int told apart), the
carried state of record_steps.py's `ws`, plus ObsCompat's fields, `_scored`, ShopActionsWrapper's `over_cap` and the
engine's `state_hash`. It also writes both routes in record_steps.py's record format (`<case>_python.jsonl.gz`,
`<case>_native.jsonl.gz`) so `compare_steps.py` can compare them, and a JSON summary per case.

Injection (when natural play does not reach a branch): the Python route's live snapshot is edited once (pure JSON, or
`_core.Game.from_snapshot` + jackdaw's debug setters + `snapshot()` on a scratch game), and the same text goes to
`replace_state` on both live games:
  Python  `live_game._g.replace_state(text)`, then `py_refresh` below: the calls CompatGymEnv/BalatroEnvironment,
          RunWrapper, HandSummaryWrapper and ShopActionsWrapper make after a step's engine call, minus the step:
          BalatroEnvironment `_state` from `env_view(legality, free)`; CompatGymEnv `_hand_memo = None`,
          `_action_table = _enumerate_actions(mask, info)` (sets `last_mask`, draws the table RNG), `_output(_build_obs)`,
          `obs_compat.apply(glob, live_game)` with the reset defaults (prev_state None, action_type None); RunWrapper
          `cache.invalidate()`, `_last_obs = obs`; HandSummaryWrapper `_augment(obs)`; ShopActionsWrapper `_augment(obs)`.
          Nothing else changes (counters, episode stats, RunWrapper fields, memo, score check).
  native  `NativeEnv.inject_snapshot(text)` (`native.rs`): `engine::replace_state` (a copy of jackdaw-py's) on a clone of
          the live game, `BaseEnv::set_game` (mask, StateSummary), then the same refresh in the same order.
The injection record has `a = "inject"`, no reward, empty info. state_hash is asserted equal before and after.

The record helpers (`h`, `arr_hash`, `canon`, `fa_tuple`, `wstate`) are verbatim from record_steps.py at 1c6379c
(that file parses its CLI at import, so it is not imported).

Usage: inject_steps.py OUTDIR [--cases a,b,...|all] [--natural ENV:DRIVER:SEED0:N[:MAXSTEPS]] [--port DIR] [--list]
  DRIVER for --natural: random | ckpt:PATH | sampled:PATH. Seeds 789001-789399 only."""
from __future__ import annotations

import argparse
import base64
import collections
import dataclasses
import gzip
import hashlib
import json
import sys
import time
import traceback
from pathlib import Path

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("outdir")
ap.add_argument("--cases", default="all")
ap.add_argument("--natural", default=None)
ap.add_argument("--port", default=str(Path(__file__).resolve().parents[5]))
ap.add_argument("--list", action="store_true")
ap.add_argument("--scan", default=None, help="native only, ENV:DRIVER:SEED0:N: episode lengths (the 600 cap search)")
ap.add_argument("--keep-going", action="store_true", help="natural: continue after a differing game")
ap.add_argument("--expect", choices=("auto", "pass"), default="auto",
                help="auto: a case passes as PASS, a negative control (NEGCTL) as DIFF; pass: every case must PASS (the fail-closed exit's own check). Exit 1 when any result is not the expected one (Sol build r2 finding 3)")
args = ap.parse_args()

sys.path.insert(0, str(Path(args.port) / "scripts"))
from jackdaw import _core  # noqa: E402
from jackdaw.env.balatro_env import _action_mask_to_game, _rust_view  # noqa: E402

import compat_env  # noqa: E402
import discard_menu  # noqa: E402
import honest_view  # noqa: E402
import rust_score as rs  # noqa: E402
from balatro_wrappers import run_wrapper_of  # noqa: E402
from evaluate import make_env  # noqa: E402
from native_env import make_native_env  # noqa: E402

rs.set_rng_mode("copy")         # as record_steps.py
FLAGS = {"run07": dict(honest_menu=True), "run10": dict(honest_menu=True, discard_menu=True, actions=640),
         "shop03": dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)}
SHOP_PHASES = ("shop", "pack_opening")
OUT = Path(args.outdir)
OUT.mkdir(parents=True, exist_ok=True)


def check_seed(s: int) -> int:
    assert 789001 <= s <= 789399, s
    return s


# ---------------------------------------------------------------- verbatim from record_steps.py (1c6379c)
def h(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def arr_hash(key: str, a: np.ndarray) -> str:
    a = np.ascontiguousarray(a)
    return h(f"{key}|{a.dtype.str}|{a.shape}|".encode() + a.tobytes())


def canon(v):
    if isinstance(v, np.ndarray):
        return {"__nd__": [v.dtype.str, list(v.shape), arr_hash("", v)]}
    if isinstance(v, np.generic):
        return {"__np__": [v.dtype.str, repr(v.item())]}
    if isinstance(v, float):
        return {"__f__": repr(v)}
    if isinstance(v, (bool, int, str)) or v is None:
        return v
    if isinstance(v, dict):
        d = {str(k): canon(v[k]) for k in sorted(v, key=str)}
        return d if type(v) is dict else {"__type__": type(v).__name__, "items": d}
    if isinstance(v, tuple):
        return {"__tuple__": [canon(x) for x in v]}
    if isinstance(v, list):
        return [canon(x) for x in v]
    if dataclasses.is_dataclass(v):
        return {"__dc__": type(v).__name__, **{f.name: canon(getattr(v, f.name)) for f in dataclasses.fields(v)}}
    if hasattr(v, "value") and type(v).__module__.startswith("enum"):
        return canon(v.value)
    return {"__repr__": repr(v)}


def fa_tuple(fa) -> list:
    ct = getattr(fa, "card_target", None)
    return [int(fa.action_type), None if fa.entity_target is None else int(fa.entity_target),
            None if ct is None else [int(i) for i in ct]]


def strict(v):
    """canon with Python's bool and int told apart (Sol r1 finding 4: True == 1 under ==)."""
    if isinstance(v, bool):
        return {"__bool__": v}
    if isinstance(v, int):
        return {"__int__": v}
    if isinstance(v, np.ndarray):
        return {"__nd__": [v.dtype.str, list(v.shape), arr_hash("", v)]}
    if isinstance(v, np.generic):
        return {"__np__": [v.dtype.str, repr(v.item())]}
    if isinstance(v, float):
        return {"__f__": repr(v)}
    if isinstance(v, str) or v is None:
        return v
    if isinstance(v, dict):
        return {"__type__": type(v).__name__, "items": [[strict(k), strict(v[k])] for k in sorted(v, key=str)]}
    if isinstance(v, tuple):
        return {"__tuple__": [strict(x) for x in v]}
    if isinstance(v, list):
        return [strict(x) for x in v]
    return {"__repr__": type(v).__name__ + ":" + repr(v)}


# ---------------------------------------------------------------- observational capture (Python route)
cap: dict = {}


def _reset_cap():
    cap.clear()
    cap.update(bounds=None, dseed=None, deck_len=None, keeps=None, subsample=[])


_reset_cap()
_sb = honest_view.score_bounds


def _score_bounds(cache, phase):
    b = _sb(cache, phase)
    cap["bounds"] = b
    return b


honest_view.score_bounds = _score_bounds
_ss = discard_menu._state_seed


def _state_seed(hand, deck, need, gs):
    s = _ss(hand, deck, need, gs)
    cap["dseed"], cap["deck_len"] = s, len(deck)
    return s


discard_menu._state_seed = _state_seed
_ks = discard_menu.keep_sets


def _keep_sets(hand, best):
    out = _ks(hand, best)
    cap["keeps"] = [len(hand), [list(k) for k in out]]
    return out


discard_menu.keep_sets = _keep_sets
_sub = compat_env._subsample


def _subsample(items, budget, rng):
    if len(items) > budget:
        cap["subsample"].append([len(items), budget])
    return _sub(items, budget, rng)


compat_env._subsample = _subsample


# ---------------------------------------------------------------- the pair
def py_refresh(P) -> dict:
    """The Python stack's refresh after `replace_state` on the live game (module docstring)."""
    base, inner = P.base, P.base._inner
    game = base.live_game
    obs_, mask_, state_, splits = _rust_view(game._g.env_view(inner._legality(), inner._free_moves_allowed()))
    inner._state = state_
    info = {"game": game, "state": state_, "shop_splits": splits, "observation": obs_, "action_mask": mask_}
    base._hand_memo = None
    base._action_table = base._enumerate_actions(_action_mask_to_game(mask_), info)
    obs = base._output(base._build_obs(obs_.to_game_observation()))
    base.obs_compat.apply(obs["global"], base.live_game)
    P.rw.cache.invalidate()
    P.rw._last_obs = obs
    obs = P.hs._augment(obs)
    if P.sw is not None:
        obs = P.sw._augment(obs)
    return obs


def oc_py(oc) -> dict:
    r = oc._rec
    lh = oc._last_hand
    return {"rec": [[repr(float(x)) for x in r.blind_cols], repr(float(r.blind_chips)), repr(float(r.chips)),
                    int(r.hands_left), int(r.discards_left), r.next_on_deck, bool(r.after_boss)],
            "active": bool(oc._active), "post_round": bool(oc._post_round),
            "last_hand": None if lh is None else [[repr(float(x)) for x in lh[0]], repr(float(lh[1])),
                                                  None if lh[2] is None else str(lh[2])],
            "prev": None if oc._prev is None else [str(oc._prev[0]), int(oc._prev[1]), int(oc._prev[2])],
            "rr": None if oc._rr is None else repr(float(oc._rr)), "rr_read": bool(oc._rr_read)}


def oc_nat(o: dict) -> dict:
    r = o["rec"]
    lh = o["last_hand"]
    pv = o["prev"]
    return {"rec": [[repr(float(x)) for x in r["blind_cols"]], repr(float(r["blind_chips"])), repr(float(r["chips"])),
                    int(r["hands_left"]), int(r["discards_left"]), r["next_on_deck"], bool(r["after_boss"])],
            "active": bool(o["active"]), "post_round": bool(o["post_round"]),
            "last_hand": None if lh is None else [[repr(float(x)) for x in lh["cols"]], repr(float(lh["blind_chips"])),
                                                  lh["on_deck"]],
            "prev": None if pv is None else [pv["phase"], int(pv["hands"]), int(pv["discards"])],
            "rr": None if o["rr"] is None else repr(float(o["rr"])), "rr_read": bool(o["rr_read"])}


class Diff(Exception):
    pass


class StopCase(Exception):
    """Both routes raised the same exception; the case ends there (recorded in notes)."""


class Pair:
    def __init__(self, env_name: str, prefix: str, max_steps: int = 600, label: str = "case"):
        self.env_name, self.label = env_name, label
        fl = FLAGS[env_name]
        self.shop = fl.get("shop_actions", False)
        self.py = make_env(seed_prefix=prefix, max_steps=max_steps, **fl)
        self.rw = run_wrapper_of(self.py)
        self.base = self.rw.env
        self.hs = self.py.env if self.shop else self.py
        self.sw = self.py if self.shop else None
        self.nat = make_native_env(seed_prefix=prefix, max_steps=max_steps, **fl)
        self.k, self.t = -1, 0
        self.fp = gzip.open(OUT / f"{label}_python.jsonl.gz", "wt")
        self.fn = gzip.open(OUT / f"{label}_native.jsonl.gz", "wt")
        prov = provenance()
        for f, route in ((self.fp, "python:inject"), (self.fn, "native")):
            f.write(json.dumps({"header": {"case": label, "env": env_name, "prefix": prefix, "max_steps": max_steps},
                                "route": route, "provenance": prov}) + "\n")
        self.steps_compared = 0
        self.branch_steps: collections.Counter = collections.Counter()
        self.notes: list = []
        self.done = False
        self.obs = None
        self.drv = np.random.default_rng(0)
        self.memo_blind = None      # (ante, blind_on_deck, round) when the memo was last written

    def close(self):
        self.fp.close()
        self.fn.close()

    # --- reads (Python route)
    @property
    def game(self):
        return self.base.live_game

    def snap(self) -> dict:
        return json.loads(self.game._g.snapshot())

    def table(self) -> list:
        return [fa_tuple(fa) for fa in self.base._action_table]

    def mask(self) -> np.ndarray:
        return np.asarray(self.py.action_masks(), dtype=bool)

    def phase(self) -> str:
        return self.rw.cache.phase

    def hand(self) -> list:
        return self.game._view("hand") or []

    # --- records
    def ws_py(self) -> dict:
        rw, base, hs = self.rw, self.base, self.hs
        st = base._np_rng.bit_generator.state
        inner = base._inner
        return {"game_seed": rw.cache.game.seed, "episode_count": int(inner._episode_count),
                "step_count": int(inner._step_count),
                "np_rng": [str(st["state"]["state"]), str(st["state"]["inc"]), int(st["has_uint32"]), int(st["uinteger"])],
                "memo": hs.memo.value, "rw": [rw._blinds, rw._max_ante, rw._prev_phase, bool(rw._won), rw._agent_steps,
                                              sorted(dict(rw._action_counts).items())],
                "score_check": dict(hs.score_check)}

    def ws_nat(self) -> dict:
        n = self.nat.native
        w = json.loads(n.wrapper_state_json())
        rs_ = w["wrapper"]["run"]
        t = n.np_rng_state
        return {"game_seed": n.game_seed, "episode_count": int(n.episode_count), "step_count": int(n.step_count),
                "np_rng": [str(t[0]), str(t[1]), int(t[2]), int(t[3])], "memo": w["wrapper"]["memo"].get("value"),
                "rw": [rs_.get("blinds"), rs_.get("max_ante"), rs_.get("prev_phase"), bool(rs_.get("won")),
                       rs_.get("agent_steps"), sorted((k, v) for k, v in rs_.get("action_counts", []))],
                "score_check": w["wrapper"]["score_check"]}

    def extra_py(self) -> dict:
        sc = sorted([list(k), [int(v[0]), int(v[1])]] for k, v in self.hs._scored.items())
        return {"sh": self.game._g.state_hash(), "oc": oc_py(self.base.obs_compat), "scored": sc,
                "over_cap": None if self.sw is None else [int(self.sw.over_cap.get("shop", 0)),
                                                          int(self.sw.over_cap.get("pack_opening", 0))],
                "not_ported_count": int(self.base.not_ported_count), "ep": [repr(float(self.base._episode_max_ante)),
                                                                             int(self.base._episode_blinds_beaten)]}

    def extra_nat(self) -> dict:
        n = self.nat.native
        w = json.loads(n.wrapper_state_json())
        sc = sorted([list(c), [int(v[0]), int(v[1])]] for c, v in w["wrapper"]["scored"])
        b = w["base"]
        return {"sh": n.state_hash(), "oc": oc_nat(w["wrapper"]["obs_compat"]), "scored": sc,
                "over_cap": None if not self.shop else list(n.over_cap_counts()),
                "not_ported_count": int(b["not_ported_count"]), "ep": [repr(float(b["ep_max_ante"])), int(b["ep_blinds"])]}

    def rec(self, route, seed, a, obs, mask, r, term, trunc, info, table) -> dict:
        keys = sorted(obs)
        return {"k": self.k, "t": self.t, "seed": seed, "a": a,
                "obs": {key: arr_hash(key, obs[key]) for key in keys},
                "mask": h(np.ascontiguousarray(mask, dtype=bool).tobytes()),
                "r": None if r is None else repr(float(r)), "term": bool(term), "trunc": bool(trunc),
                "info": canon(info), "ws": canon(self.ws_py() if route == "py" else self.ws_nat()),
                "table_h": h(json.dumps(table).encode()),
                "raw": {key: [obs[key].dtype.str, list(obs[key].shape),
                              base64.b64encode(np.ascontiguousarray(obs[key]).tobytes()).decode()] for key in keys},
                "raw_mask": np.packbits(np.asarray(mask, dtype=bool)).tobytes().hex()}

    def compare(self, seed, a, po, no, pr, nr, pterm, nterm, ptrunc, ntrunc, pinfo, ninfo):
        pm, nm = self.mask(), self.nat.action_masks()
        pt, nt = self.table(), self.nat.table_tuples()
        rp = self.rec("py", seed, a, po, pm, pr, pterm, ptrunc, pinfo, pt)
        rn = self.rec("nat", seed, a, no, nm, nr, nterm, ntrunc, ninfo, nt)
        xp, xn = self.extra_py(), self.extra_nat()
        fl = self.flags(a)
        rp["flags"] = fl
        rp["x"], rn["x"] = xp, xn
        self.fp.write(json.dumps(rp, separators=(",", ":")) + "\n")
        self.fn.write(json.dumps(rn, separators=(",", ":")) + "\n")
        bad = []
        if sorted(po) != sorted(no):
            bad.append(("obs_keys", sorted(po), sorted(no)))
        for key in sorted(set(po) & set(no)):
            x, y = po[key], no[key]
            if x.dtype != y.dtype or x.shape != y.shape or x.tobytes() != y.tobytes():
                idx = None
                if x.shape == y.shape:
                    d = np.flatnonzero(np.asarray(x).ravel() != np.asarray(y).ravel())
                    idx = [[int(i), repr(float(np.asarray(x).ravel()[i])), repr(float(np.asarray(y).ravel()[i]))] for i in d[:8]]
                bad.append(("obs." + key, str(x.dtype) + str(x.shape), str(y.dtype) + str(y.shape), idx))
        if pm.dtype != nm.dtype or pm.shape != nm.shape or not np.array_equal(pm, nm):
            bad.append(("mask", np.flatnonzero(pm).tolist()[:20], np.flatnonzero(nm).tolist()[:20]))
        if pt != nt:
            bad.append(("table", len(pt), len(nt)))
        for f in ("r", "term", "trunc", "ws"):
            if rp[f] != rn[f]:
                bad.append((f, rp[f], rn[f]))
        if strict(pinfo) != strict(ninfo):
            bad.append(("info", json.dumps(strict(pinfo))[:1500], json.dumps(strict(ninfo))[:1500]))
        for f in xp:
            if xp[f] != xn[f]:
                bad.append(("x." + f, xp[f], xn[f]))
        self.steps_compared += 1
        for b in fl.get("branches", []):
            self.branch_steps[b] += 1
        if bad:
            raise Diff(json.dumps({"case": self.label, "k": self.k, "t": self.t, "a": a, "diffs": bad}, default=str)[:20000])

    # --- actions
    def reset(self, seed: int | None):
        _reset_cap()
        self.k += 1
        self.t = 0
        po, pi = self.py.reset(seed=seed) if seed is not None else self.py.reset()
        no, ni = self.nat.reset(seed=seed)
        self.memo_blind = None
        self.prev_phase = None
        self.compare(seed, None, po, no, None, None, False, False, False, False, pi, ni)
        gs = self.rw.cache.game.seed
        for f in (self.fp, self.fn):
            f.write(json.dumps({"k": self.k, "game_seed": gs if f is self.fp else self.nat.native.game_seed}) + "\n")
        self.obs, self.done = po, False
        self.prev_phase = self.phase()
        return po

    def step(self, a: int):
        assert not self.done
        _reset_cap()
        self.prev_phase = self.phase()
        tab = self.table()
        self.last_entry = tab[a] if a < len(tab) else None
        if getattr(self, "play_probe", None):
            sn = self.snap()["areas"]
            self.pre_cons = [c["center"] for c in sn["consumables"]]
            self.pre_centers = {c["sort_id"]: (c["center"] if c["center"] != "c_base" or not c.get("seal")
                                               else "c_base") + (f"+{c['seal']}" if c.get("seal") else "")
                                for ar in ("jokers", "hand") for c in sn[ar]}
        if self.last_entry is not None and self.last_entry[0] == 0:     # PlayHand: where the memo is written
            st = self.rw.cache.state
            self.memo_blind = (int(st.ante), str(st.blind_on_deck), int(self.snap()["game"]["round"]))
        pe = ne = None
        try:
            po, pr, pterm, ptrunc, pinfo = self.py.step(a)
        except Exception as e:  # noqa: BLE001
            pe = [type(e).__name__, str(e)[:300]]
        try:
            no, nr, nterm, ntrunc, ninfo = self.nat.step(a)
        except Exception as e:  # noqa: BLE001
            ne = [type(e).__name__, str(e)[:300]]
        self.t += 1
        if pe or ne:
            for f, x in ((self.fp, pe), (self.fn, ne)):
                f.write(json.dumps({"k": self.k, "t": self.t, "a": a, "exc": x}) + "\n")
            if pe != ne:
                raise Diff(json.dumps({"case": self.label, "t": self.t, "exc_py": pe, "exc_nat": ne}))
            self.notes.append({"t": self.t, "exception_both": pe})
            self.done = True
            return None
        self.last_info = pinfo
        self.compare(None, a, po, no, pr, nr, pterm, nterm, ptrunc, ntrunc, pinfo, ninfo)
        self.obs, self.done = po, bool(pterm or ptrunc)
        return po

    def inject(self, edit, note: str = ""):
        """`edit(snapshot dict) -> snapshot text`; the same text replaces both live games' states."""
        _reset_cap()
        s0p, s0n = self.game._g.state_hash(), self.nat.native.state_hash()
        if s0p != s0n:
            raise Diff(json.dumps({"case": self.label, "pre_inject_state_hash": [s0p, s0n]}))
        text = edit(self.snap())
        pe = ne = None
        try:
            self.game._g.replace_state(text)
            po = py_refresh(self)
        except Exception as e:  # noqa: BLE001
            pe = [type(e).__name__, str(e)[:300]]
        try:
            no = self.nat.inject_snapshot(text)
        except Exception as e:  # noqa: BLE001
            ne = [type(e).__name__, str(e)[:300]]
        self.t += 1
        if pe or ne:
            for f, x in ((self.fp, pe), (self.fn, ne)):
                f.write(json.dumps({"k": self.k, "t": self.t, "a": "inject", "exc": x}) + "\n")
            if pe != ne:
                raise Diff(json.dumps({"case": self.label, "t": self.t, "inject_exc_py": pe, "inject_exc_nat": ne}))
            self.notes.append({"t": self.t, "inject": note, "exception_both": pe})
            self.done = True
            raise StopCase(pe)
        self.compare(None, "inject", po, no, None, None, False, False, False, False, {}, {})
        self.notes.append({"t": self.t, "inject": note})
        self.obs = po
        return po

    def pick(self, pred, what: str = ""):
        if self.done:
            raise StopCase("episode over")
        m = self.mask()
        for i, e in enumerate(self.table()):
            if m[i] and pred(*e):
                return self.step(i)
        raise RuntimeError(f"{self.label}: no legal action for {what} at t={self.t} phase={self.phase()} table={self.table()[:40]}")

    def has(self, pred) -> bool:
        m = self.mask()
        return any(m[i] and pred(*e) for i, e in enumerate(self.table()))

    def rand(self, n: int):
        for _ in range(n):
            if self.done:
                return
            m = self.mask()
            if not m.any():                 # nothing legal: RunWrapper's dead end (an index past the table)
                self.step(len(self.table()))
            else:
                self.step(int(self.drv.choice(np.flatnonzero(m))))

    def to_phase(self, phase: str, n: int = 60, pref=None):
        for _ in range(n):
            if self.done or self.phase() == phase:
                return
            if pref is not None and self.has(pref):
                self.pick(pref)
            else:
                self.rand(1)
        if self.phase() != phase:
            raise RuntimeError(f"{self.label}: did not reach {phase} (at {self.phase()})")

    # --- branch predicates on the Python route, after the current record's state
    def flags(self, a) -> dict:
        fl: dict = {"phase": self.phase(), "table_len": len(self.base._action_table)}
        br: list = []
        g = self.game
        hand = self.hand()
        ph = fl["phase"]
        fd = [c for c in hand if c.get("facing") == "back"]
        up = [c for c in hand if c.get("facing") != "back"]
        if fd:
            br.append("facedown_in_play" if ph == "selecting_hand" else f"facedown_outside_play:{ph}")
            if any(c.get("debuff") for c in up):
                br.append("facedown_plus_faceup_debuffed_232")
            if not up:
                br.append("all_facedown" + ("" if ph == "selecting_hand" else f":{ph}"))
        n_tab = len(self.base._action_table)
        if n_tab > 640 or any(b == 640 for _, b in cap["subsample"]):
            br.append("table_over_640_subsample")
        if cap["subsample"]:
            fl["subsample"] = cap["subsample"]
        tab = self.table()
        if ph in ("selecting_hand", "pack_opening"):
            aura = [e for e in tab if e[0] in (11, 14) and e[2] is not None and len(e[2]) == 1
                    and self._entity_key(e[0], e[1]) == "c_aura"]
            if aura:
                ed = [c for c in hand if c.get("edition")]
                br.append(f"aura_{'consumable' if aura[0][0] == 11 else 'pack'}_{'with' if ed else 'without'}_editions")
                fl["aura_entries"] = len(aura)
        snap = self.snap()
        n_cons, n_pack = len(snap["areas"]["consumables"]), len(snap["areas"]["pack_cards"])
        if n_cons > 2:
            br.append("consumables_over_2_rows_dropped")
        if n_pack > 5:
            br.append("pack_cards_over_5_rows_dropped")
        if len(snap["areas"]["jokers"]) > 5:
            br.append("jokers_over_5_rows_dropped")
        if self.shop and ph in SHOP_PHASES and n_tab > 32:
            br.append(f"shop_table_over_cap:{ph}")
        # idle-only fallback: RunWrapper's idle masking left nothing, the base prefix mask restored
        if ph == "selecting_hand" and n_tab and all(e[0] >= 15 for e in tab):
            br.append("idle_only_fallback")
            if self.rw.cache.forced_card is not None:
                br.append("idle_only_fallback_then_bell")
        if self.rw.cache.forced_card is not None:
            br.append("bell_forced_card")
        # discard memo
        mv = self.hs.memo.value
        if mv is None:
            br.append("memo_absent")
        elif ph == "selecting_hand":
            st = self.rw.cache.state
            cur = (int(st.ante), str(st.blind_on_deck), int(snap["game"]["round"]))
            br.append("memo_positive" if mv > 0 else "memo_zero")
            if self.memo_blind is not None and cur != self.memo_blind:
                br.append("memo_stale_across_blind")
        # discard menu gates (Python discard_menu.compute_discard_menu order)
        b = cap["bounds"]
        if self.env_name != "run07" and ph == "selecting_hand" and b is not None and b[1] and (mv or 0) > 0 and not fd:
            need = b[0]
            lows = [lo for _, lo, _, _ in b[1]]
            best_s = max(lows)
            if best_s < need:
                deck_n = len(snap["areas"]["deck"])
                if deck_n == 0:
                    br.append("discard_empty_deck")
                elif cap["keeps"] is not None:
                    br.append("discard_menu_drawn")
                    if lows.count(best_s) > 1:
                        br.append("discard_tied_best")
                    n, keeps = cap["keeps"]
                    slots = {tuple(e[2]) for e in tab[:640] if e[0] == 1}
                    disc = [tuple(i for i in range(n) if i not in k) for k in keeps]
                    if any(d and d in slots and len(d) > deck_n for d in disc):
                        br.append("discard_short_deck")
                    fl["deck_len"] = deck_n
        # ObsCompat transitions
        prev = self.prev_phase
        if a is not None and prev is not None and prev != ph:
            br.append(f"phase:{prev}->{ph}")
        if self.last_entry_type(a) == 12:
            br.append("voucher_redeemed")
        oc = self.base.obs_compat
        if oc._rr is not None and ph in ("selecting_hand", "game_over"):
            br.append("rr21_zero_free_reroll" if oc._rr == 0 else "rr21_written")
        if ph == "game_over":
            br.append("game_over")
        info = getattr(self, "last_info", None) if a is not None else None
        if info:
            if "score/last" in info:
                br.append("score_check")
            if "run/dead_end" in info:
                br.append("dead_end" + (f":{prev}" if prev else ""))
        st = getattr(self, "play_probe", None)
        if st is not None and a is not None and self.last_entry_type(a) == 0:
            cons = [c["center"] for c in snap["areas"]["consumables"]]
            if len(cons) > len(getattr(self, "pre_cons", [])):
                br.append("fired:consumable_created:" + ",".join(cons[len(self.pre_cons):]))
            lp = self.game._g.last_play_json()
            if lp:
                lp = json.loads(lp)
                fl["last_play"] = lp
                who = getattr(self, "pre_centers", {})
                for ev in lp.get("events", []):
                    src = who.get(ev.get("card"), "?")
                    tgt = who.get(ev.get("target")) if ev.get("target") is not None else None
                    eff = [k for k in ("x_mult", "mult", "chips", "dollars") if k in ev and ev["kind"] != "hand"]
                    if ev.get("kind") == "retrigger":
                        br.append(f"fired:retrigger:{src}->{tgt}")
                    elif ev.get("kind") == "joker":
                        br.append(f"fired:joker:{src}" + (f"(on {tgt})" if tgt else "") + ":" + ",".join(eff))
                    elif ev.get("kind") == "card" and src not in ("c_base", "?"):
                        br.append(f"fired:card:{src}:" + ",".join(eff))
                    elif ev.get("kind") not in ("hand", "card", "joker"):
                        br.append(f"fired:{ev.get('kind')}:{src}")
        fl["branches"] = br
        return fl

    def last_entry_type(self, a):
        e = getattr(self, "last_entry", None)
        return None if (a is None or a == "inject" or e is None) else e[0]

    def _entity_key(self, t, e):
        area = "consumables" if t == 11 else "pack_cards"
        cards = self.game._view(area) or []
        return cards[e].get("center") if e is not None and e < len(cards) else None


def provenance() -> dict:
    import importlib
    import importlib.metadata as md
    import platform
    pv = {"platform": platform.platform(), "python": platform.python_version()}
    for pkg in ("numpy", "gymnasium", "torch", "stable_baselines3", "sb3_contrib", "jackdaw", "balatro_native"):
        try:
            pv[pkg] = md.version(pkg)
        except Exception:  # noqa: BLE001
            pv[pkg] = None
    for mod in ("jackdaw._core", "balatro_native._native"):
        try:
            m = importlib.import_module(mod)
            pv[mod + ".sha256"] = h(Path(m.__file__).read_bytes())
        except Exception:  # noqa: BLE001
            pass
    cf = Path(args.port) / "COMMIT"
    pv["port_commit"] = cf.read_text().strip() if cf.exists() else None
    return pv


# ---------------------------------------------------------------- edit helpers
def scratch(snap: dict, fn) -> str:
    """Apply jackdaw debug setters to a scratch game made from the snapshot; return its snapshot text."""
    g = _core.Game.from_snapshot(json.dumps(snap))
    fn(g)
    return g.snapshot()


def dumps(snap: dict) -> str:
    return json.dumps(snap)


def hand_ids(P) -> list:
    return [c["sort_id"] for c in P.hand()]


def is_select_blind(t, e, c):
    return t == 2


def is_play(t, e, c):
    return t == 0


def is_discard(t, e, c):
    return t == 1


def set_boss(snap: dict, key: str) -> dict:
    """At blind_select: Small and Big done, the Boss `key` up next."""
    rr = snap["round_resets"]
    rr["blind_choices"]["Boss"] = key
    rr["blind_states"].update(Small="Defeated", Big="Defeated", Boss="Select")
    snap["game"]["blind_on_deck"] = "Boss"
    return snap


def win_round(P):
    """In hand play: chips set to the blind's target by an injection, then one play ends the round."""
    def edit(s):
        s["game"]["chips"] = s["blind"]["chips"]
        return dumps(s)
    P.inject(edit, "chips = blind chips")
    P.pick(is_play, "PlayHand")


# ---------------------------------------------------------------- cases
CASES: dict = {}


def case(env: str, seed: int, prefix: str = "W3G9"):
    def deco(fn):
        CASES[fn.__name__] = (env, check_seed(seed), prefix, fn)
        return fn
    return deco


@case("run10", 789001)
def idle_only_fallback(P):
    P.pick(is_select_blind, "SelectBlind")

    def edit(s):
        a = s["areas"]
        s = json.loads(scratch(s, _add(("j_joker", {"eternal": True}), ("j_greedy_joker", {"eternal": True}))))   # eternal: no SellJoker; debug_add settles (refills the hand)
        a = s["areas"]
        a["discard"].extend(a["hand"])
        a["hand"] = []
        return dumps(s)
    P.inject(edit, "hand cards moved to the discard pile + 2 eternal jokers: only SwapJokers entries (idle), hands left 4")
    P.rand(6)


@case("run10", 789031)
def idle_hands0_discards0(P):
    P.pick(is_select_blind, "SelectBlind")

    def edit(s):
        s["current_round"]["hands_left"] = 0
        s["current_round"]["discards_left"] = 0
        return dumps(s)
    P.inject(edit, "hands_left = discards_left = 0 (hand kept)")
    P.rand(6)


@case("run10", 789002)
def idle_only_fallback_bell(P):
    P.inject(lambda s: dumps(set_boss(s, "bl_final_bell")), "boss up next: Cerulean Bell")
    P.pick(is_select_blind, "SelectBlind (Bell)")
    assert P.rw.cache.forced_card is not None, "Bell forced no card"

    def edit(s):
        s["current_round"]["hands_left"] = 0
        s["current_round"]["discards_left"] = 0
        return dumps(s)
    P.inject(edit, "hands_left = discards_left = 0 under the Bell (forced card kept)")
    P.rand(6)


@case("run10", 789032)
def idle_only_fallback_bell_empty_hand(P):
    P.inject(lambda s: dumps(set_boss(s, "bl_final_bell")), "boss up next: Cerulean Bell")
    P.pick(is_select_blind, "SelectBlind (Bell)")

    def edit(s):
        a = s["areas"]
        a["discard"].extend(a["hand"])
        a["hand"] = []
        return dumps(s)
    P.inject(edit, "hand emptied under the Bell: empty table (dead end next)")
    P.rand(6)


@case("run10", 789003)
def bell_natural_play(P):
    P.inject(lambda s: dumps(set_boss(s, "bl_final_bell")), "boss up next: Cerulean Bell")
    P.pick(is_select_blind, "SelectBlind (Bell)")
    P.rand(12)


def _add(*specs):
    def fn(g):
        for key, kw in specs:
            g.debug_add(key, **kw)
    return fn


@case("run10", 789004)
def aura_consumable_without_editions(P):
    P.pick(is_select_blind)
    P.inject(lambda s: scratch(s, _add(("c_aura", {}))), "debug_add c_aura (hand has no editions)")
    P.pick(lambda t, e, c: t == 11 and c is not None and len(c) == 1, "UseConsumable Aura on one card")
    P.rand(8)


@case("run10", 789005)
def aura_consumable_with_editions(P):
    P.pick(is_select_blind)
    P.inject(lambda s: scratch(s, _add(("c_aura", {}), ("H_A", {"edition": "foil"}), ("S_K", {"edition": "holo"}))),
             "debug_add c_aura + foil H_A + holo S_K into hand")
    P.pick(lambda t, e, c: t == 11 and c is not None and len(c) == 1, "UseConsumable Aura")
    P.rand(8)


def _ethereal_pack(P):
    """Small blind's tag = Ethereal Tag; skip: the free Spectral pack opens at once (deals a hand)."""
    def edit(s):
        s["round_resets"]["blind_tags"]["Small"] = "tag_ethereal"
        return dumps(s)
    P.inject(edit, "Small blind tag = tag_ethereal")
    P.pick(lambda t, e, c: t == 3, "SkipBlind")


def _pack_card_to(key: str, idx: int = 0, edition_cards: bool = False):
    def edit(s):
        pc = s["areas"]["pack_cards"]
        g = _core.Game.from_snapshot(json.dumps(s))
        # the same card made by debug_add in a scratch run's consumables, moved into the pack slot
        g2 = _core.Game.from_snapshot(json.dumps(s))
        g2.debug_add(key)
        s2 = json.loads(g2.snapshot())
        newc = s2["areas"]["consumables"][-1]
        newc["sort_id"] = pc[idx]["sort_id"]
        pc[idx] = newc
        del g
        return dumps(s)
    return edit


@case("run10", 789006)
def aura_pack_without_editions(P):
    _ethereal_pack(P)
    assert P.phase() == "pack_opening", P.phase()
    P.inject(_pack_card_to("c_aura"), "pack card 0 -> c_aura")
    P.pick(lambda t, e, c: t == 14 and c is not None and len(c) == 1, "PickPackCard Aura")
    P.rand(8)


@case("run10", 789007)
def aura_pack_with_editions(P):
    _ethereal_pack(P)
    assert P.phase() == "pack_opening", P.phase()

    def edit(s):
        s = json.loads(_pack_card_to("c_aura")(s))
        for c in s["areas"]["hand"][:2]:
            c["edition"] = {"foil": True, "type": "foil"} if False else c["edition"]
        return dumps(s)
    # editions via a scratch debug_add of an edition card and copying its edition field
    def edit2(s):
        s = json.loads(_pack_card_to("c_aura")(s))
        g = _core.Game.from_snapshot(json.dumps(s))
        g.debug_add("H_A", edition="polychrome")
        ed = [c for c in json.loads(g.snapshot())["areas"]["hand"] + json.loads(g.snapshot())["areas"]["deck"]
              if c.get("edition")]
        assert ed, "no edition card made"
        for c in s["areas"]["hand"][:2]:
            c["edition"] = ed[0]["edition"]
        return dumps(s)
    P.inject(edit2, "pack card 0 -> c_aura; hand cards 0-1 polychrome")
    P.pick(lambda t, e, c: t == 14 and c is not None and len(c) == 1, "PickPackCard Aura")
    P.rand(8)


@case("run10", 789008)
def whole_table_subsample_640(P):
    P.pick(is_select_blind)

    def edit(s):
        s["game"]["hand_size"] = 11
        hand, deck = s["areas"]["hand"], s["areas"]["deck"]
        while len(hand) < 11:
            hand.append(deck.pop())
        return scratch(s, _add(("c_star", {})))
    P.inject(edit, "11-card hand (3 cards moved from the deck) + c_star")
    P.rand(6)


@case("run07", 789009)
def whole_table_subsample_500_run07(P):
    P.pick(is_select_blind)

    def edit(s):
        s["game"]["hand_size"] = 11
        hand, deck = s["areas"]["hand"], s["areas"]["deck"]
        while len(hand) < 11:
            hand.append(deck.pop())
        return scratch(s, _add(("c_star", {})))
    P.inject(edit, "11-card hand + c_star (run07, A=500)")
    P.rand(6)


@case("run10", 789010)
def facedown_debuffed_232(P):
    P.inject(lambda s: dumps(set_boss(s, "bl_club")), "boss up next: The Club (clubs debuffed)")
    P.pick(is_select_blind)

    def edit(s):
        hand = s["areas"]["hand"]
        nclub = 0
        for c in hand:
            if c["base"].get("suit") == "Clubs":
                nclub += 1
        # face down two cards that are not clubs
        k = 0
        for c in hand:
            if c["base"].get("suit") != "Clubs" and k < 2:
                c["facing"] = "back"
                k += 1
        return dumps(s)
    P.inject(edit, "two non-club hand cards face down under The Club")
    P.rand(10)


@case("run10", 789011)
def discard_short_deck(P):
    P.pick(is_select_blind)
    P.pick(is_play, "PlayHand (memo set)")

    def edit(s):
        s["areas"]["discard"].extend(s["areas"]["deck"][3:])
        s["areas"]["deck"] = s["areas"]["deck"][:3]
        s["blind"]["chips"] = 100000
        return dumps(s)
    P.inject(edit, "deck cut to 3 cards (rest to the discard pile), blind chips 100000 (no play clears)")
    P.rand(6)


@case("run10", 789012)
def discard_empty_deck(P):
    P.pick(is_select_blind)
    P.pick(is_play, "PlayHand (memo set)")
    def edit(s):
        s["areas"]["discard"].extend(s["areas"]["deck"])
        s["areas"]["deck"] = []
        s["blind"]["chips"] = 100000
        return dumps(s)
    P.inject(edit, "deck emptied into the discard pile, blind chips 100000")
    P.rand(6)


@case("run10", 789013)
def consumables_over_2(P):
    P.pick(is_select_blind)
    P.inject(lambda s: scratch(s, _add(("c_mercury", {}), ("c_venus", {}), ("c_earth", {}), ("c_mars", {}))),
             "4 planets: consumables 4 > 2 rows")
    P.rand(10)


@case("run10", 789014)
def pack_cards_over_5(P):
    _ethereal_pack(P)

    def edit(s):
        g = _core.Game.from_snapshot(json.dumps(s))
        for key in ("c_sigil", "c_ouija", "c_wraith", "c_familiar", "c_grim"):
            g.debug_add(key)
        s2 = json.loads(g.snapshot())          # sort ids and next_sort_id of the scratch run
        cons = s2["areas"]["consumables"]
        s2["areas"]["pack_cards"].extend(cons[-5:])
        del cons[-5:]
        return dumps(s2)
    P.inject(edit, "pack cards extended to > 5 (5 spectral cards made by debug_add)")
    P.rand(6)


@case("shop03", 789015)
def shop_over_cap_shop_phase(P):
    P.pick(is_select_blind)
    win_round(P)
    P.to_phase("shop", pref=lambda t, e, c: t == 4)

    def edit(s):
        s["game"]["dollars"] = 500
        return scratch(s, _add(*[(k, {"edition": "negative"}) for k in
                                 ("j_joker", "j_greedy_joker", "j_lusty_joker", "j_wrathful_joker", "j_gluttenous_joker",
                                  "j_jolly", "j_zany", "j_mad", "j_crazy", "j_droll")],
                               ("c_mercury", {}), ("c_venus", {})))
    P.inject(edit, "10 negative jokers + 2 planets + $500 in the shop")
    P.rand(10)


@case("shop03", 789016)
def shop_over_cap_pack_phase(P):
    P.inject(lambda s: (s["round_resets"]["blind_tags"].__setitem__("Small", "tag_charm"), dumps(s))[1],
             "Small blind tag = tag_charm (Mega Arcana pack)")
    P.pick(lambda t, e, c: t == 3, "SkipBlind")
    assert P.phase() == "pack_opening", P.phase()
    P.rand(6)


@case("shop03", 789017)
def shop03_dead_end_in_shop(P):
    P.pick(is_select_blind)
    win_round(P)
    P.to_phase("shop", pref=lambda t, e, c: t == 4)
    P.step(len(P.table()) + 1)          # past the table: RunWrapper's dead end


@case("shop03", 789018)
def shop03_dead_end_in_pack(P):
    P.inject(lambda s: (s["round_resets"]["blind_tags"].__setitem__("Small", "tag_charm"), dumps(s))[1], "tag_charm")
    P.pick(lambda t, e, c: t == 3, "SkipBlind")
    P.step(len(P.table()) + 3)


@case("run10", 789019)
def rr21_free_reroll_zero(P):
    def edit(s):
        s["round_resets"]["temp_reroll_cost"] = 0
        return scratch(s, _add(("j_chaos", {})))
    P.inject(edit, "temp_reroll_cost = 0 (a D6 Tag fired) + Chaos the Clown (free reroll at SelectBlind)")
    P.pick(is_select_blind)
    P.rand(4)


@case("run10", 789020)
def rr21_positive(P):
    P.inject(lambda s: (s["round_resets"].__setitem__("temp_reroll_cost", 0), dumps(s))[1], "temp_reroll_cost = 0, no Chaos")
    P.pick(is_select_blind)
    P.rand(4)


@case("run10", 789021)
def rr21_game_over(P):
    P.inject(lambda s: (s["round_resets"].__setitem__("temp_reroll_cost", 0), dumps(s))[1], "temp_reroll_cost = 0")
    P.pick(is_select_blind)

    def edit(s):
        s["current_round"]["hands_left"] = 1
        return dumps(s)
    P.inject(edit, "one hand left")
    P.pick(is_play)                      # chips short: game over with [21] written


def _chance_case(P, jokers, cards, prob=None, play_ids_from_added=True):
    P.pick(is_select_blind)

    def edit(s):
        if prob is not None:
            s["game"]["probabilities_normal"] = prob
        g = _core.Game.from_snapshot(json.dumps(s))
        for key, kw in jokers:
            g.debug_add(key, **kw)
        for key, kw in cards:
            g.debug_add(key, **kw)
        return g.snapshot()
    P.inject(edit, f"jokers {[j for j, _ in jokers]}, cards {cards}, probabilities_normal {prob}")
    P.play_probe = True
    P.game._g.record_scoring = True       # read-only trace on the Python route ("recording never changes the run")
    ids = hand_ids(P)
    want = set(ids[-len(cards):]) if cards else set()
    pos = [i for i, sid in enumerate(ids) if sid in want]

    def pred(t, e, c):
        return t == 0 and c is not None and set(pos) <= set(c)
    if pos and P.has(pred):
        P.pick(pred, "PlayHand with the added cards")
    else:
        P.pick(is_play)
    P.rand(6)


@case("run10", 789022)
def chance_blueprint_bloodstone_lucky_redseal(P):
    _chance_case(P, [("j_blueprint", {}), ("j_bloodstone", {})],
                 [("H_5", {"seal": "Red", "enhancement": "m_lucky"}), ("H_5", {"enhancement": "m_glass"})], prob=1000)


@case("run10", 789023)
def chance_brainstorm_space_hack_glass(P):
    _chance_case(P, [("j_space", {}), ("j_brainstorm", {}), ("j_hack", {})],
                 [("S_3", {"enhancement": "m_lucky"}), ("D_3", {"enhancement": "m_glass"})], prob=1000)


@case("run10", 789024)
def chance_dusk_business_reserved_8ball(P):
    def pre(P):
        pass
    P.pick(is_select_blind)

    def edit(s):
        s["game"]["probabilities_normal"] = 1000
        s["current_round"]["hands_left"] = 1        # Dusk: the final hand
        g = _core.Game.from_snapshot(json.dumps(s))
        for key in ("j_dusk", "j_business", "j_reserved_parking", "j_8_ball", "j_misprint"):
            g.debug_add(key)
        ids = [g.debug_add(key, **kw) for key, kw in (("H_K", {"enhancement": "m_lucky"}), ("C_8", {"enhancement": "m_glass"}),
                                                       ("S_Q", {}))]
        hand = [c["sort_id"] for c in json.loads(g.snapshot())["areas"]["hand"]]
        g.debug_set_hand(ids + [i for i in hand if i not in ids][:2])     # a 5-card hand: no per-type subsample
        s2 = json.loads(g.snapshot())
        s2["game"]["chips"] = 0
        return json.dumps(s2)
    P.inject(edit, "final hand; Dusk, Business Card, Reserved Parking, 8 Ball, Misprint; lucky K, glass 8, Q")
    P.play_probe = True
    P.game._g.record_scoring = True
    hand = P.snap()["areas"]["hand"]
    top3 = sorted(c["sort_id"] for c in hand)[-3:]
    pos = [i for i, c in enumerate(hand) if c["sort_id"] in top3]
    pred = (lambda t, e, c: t == 0 and c is not None and set(pos) <= set(c))
    P.pick(pred if P.has(pred) else is_play, "PlayHand with lucky K + glass 8 + Q")
    P.rand(6)


@case("run10", 789025)
def chance_natural_odds_lucky_glass(P):
    _chance_case(P, [("j_blueprint", {}), ("j_bloodstone", {}), ("j_misprint", {})],
                 [("H_5", {"seal": "Red", "enhancement": "m_lucky"}), ("H_6", {"enhancement": "m_lucky"}),
                  ("H_7", {"enhancement": "m_glass"})], prob=None)


@case("run10", 789033)
def chance_8ball_blueprint(P):
    P.pick(is_select_blind)

    def edit(s):
        s["game"]["probabilities_normal"] = 1000
        g = _core.Game.from_snapshot(json.dumps(s))
        for key in ("j_blueprint", "j_8_ball", "j_oops"):
            g.debug_add(key)
        ids = [g.debug_add(key) for key in ("C_8", "D_8")]
        hand = [c["sort_id"] for c in json.loads(g.snapshot())["areas"]["hand"]]
        g.debug_set_hand(ids + [i for i in hand if i not in ids][:3])     # a 5-card hand: no per-type subsample
        return g.snapshot()
    P.inject(edit, "Blueprint (copies 8 Ball), 8 Ball, Oops! All 6s; two 8s added; probabilities_normal 1000")
    P.play_probe = True
    P.game._g.record_scoring = True
    pos = [i for i, c in enumerate(P.snap()["areas"]["hand"]) if c["front"].endswith("_8")]
    pred = (lambda t, e, c: t == 0 and c is not None and set(pos) <= set(c) and len(c) == len(pos))
    P.pick(pred if P.has(pred) else is_play, "PlayHand: the 8s")
    P.rand(6)


@case("run10", 789026)
def wheel_facedown_draws(P):
    P.inject(lambda s: dumps(set_boss(s, "bl_wheel")), "boss up next: The Wheel")
    P.pick(is_select_blind)
    P.rand(12)


@case("run10", 789027)
def memo_stale_across_blind(P):
    P.pick(is_select_blind)
    P.pick(is_play, "PlayHand: memo written")
    win_round(P)
    P.to_phase("blind_select", n=40, pref=lambda t, e, c: t in (4, 6))
    P.pick(is_select_blind)
    P.rand(4)


@case("run10", 789028)
def memo_zero(P):
    P.pick(is_select_blind)

    def edit(s):
        s["current_round"]["discards_left"] = 0
        return dumps(s)
    P.inject(edit, "discards_left = 0 before the first play")
    P.pick(is_play, "PlayHand: memo = 0")
    P.rand(4)


@case("shop03", 789029)
def voucher_and_shop_transitions(P):
    P.pick(is_select_blind)
    win_round(P)
    P.to_phase("shop", pref=lambda t, e, c: t == 4)
    P.inject(lambda s: (s["game"].__setitem__("dollars", 200), dumps(s))[1], "$200 in the shop")
    if P.has(lambda t, e, c: t == 12):
        P.pick(lambda t, e, c: t == 12, "RedeemVoucher")
    if P.has(lambda t, e, c: t == 13):
        P.pick(lambda t, e, c: t == 13, "OpenBooster")
        P.rand(2)
    P.to_phase("blind_select", n=20, pref=lambda t, e, c: t in (6, 7))
    P.pick(is_select_blind)
    P.rand(4)


@case("run10", 789030)
def facedown_outside_play_game_over(P):
    P.inject(lambda s: dumps(set_boss(s, "bl_house")), "boss up next: The House (first hand face down)")
    P.pick(is_select_blind)

    def edit(s):
        s["current_round"]["hands_left"] = 1
        return dumps(s)
    P.inject(edit, "one hand left")
    P.pick(is_play)                      # loses: game over with face-down cards in hand?


NEGCTL: dict = {}


def negctl_inline_dollars(P):
    """Negative control (expected DIFF): the native route gets the snapshot with $1 more than the Python route."""
    P.pick(is_select_blind)
    snap = P.snap()
    text_py = dumps(snap)
    snap["game"]["dollars"] += 1
    text_nat = dumps(snap)
    P.game._g.replace_state(text_py)
    po = py_refresh(P)
    no = P.nat.inject_snapshot(text_nat)
    P.t += 1
    P.compare(None, "inject", po, no, None, None, False, False, False, False, {}, {})


NEGCTL["negctl_inline_dollars"] = ("run10", 789034, "W3G9", negctl_inline_dollars)


# ---------------------------------------------------------------- runners
def run_case(name: str) -> dict:
    env, seed, prefix, fn = CASES[name] if name in CASES else NEGCTL[name]
    P = Pair(env, prefix, label=name)
    t0 = time.time()
    res = {"case": name, "env": env, "seed": seed}
    try:
        P.reset(seed)
        try:
            fn(P)
        except StopCase:
            pass
        res["result"] = "PASS"
    except Diff as d:
        res["result"] = "DIFF"
        res["diff"] = json.loads(str(d))
    except Exception as e:  # noqa: BLE001
        res["result"] = "ERROR"
        res["error"] = traceback.format_exc()[-3000:]
    finally:
        P.close()
    res.update(steps_compared=P.steps_compared, branches=dict(P.branch_steps), notes=P.notes,
               seconds=round(time.time() - t0, 2))
    return res


def run_natural(spec: str) -> dict:
    parts = spec.split(":")
    env, driver = parts[0], parts[1]
    if driver in ("ckpt", "sampled"):
        driver = driver + ":" + parts[2]
        parts = [parts[0], driver] + parts[3:]
    seed0, n = int(parts[2]), int(parts[3])
    max_steps = int(parts[4]) if len(parts) > 4 else 600
    label = f"natural_{env}_{driver.split(':')[0]}_{Path(driver.split(':')[-1]).stem if ':' in driver else 'rand'}_{seed0}_{n}"
    P = Pair(env, "W3NAT", max_steps=max_steps, label=label)
    model = None
    if driver != "random":
        import torch
        from sb3_contrib import MaskablePPO
        torch.set_num_threads(1)
        torch.manual_seed(seed0)
        model = MaskablePPO.load(driver.split(":", 1)[1], device="cpu")
        det = driver.startswith("ckpt:")
    P.drv = np.random.default_rng(seed0)
    games, diffs, maxlen = 0, [], 0
    t0 = time.time()
    for s in range(seed0, seed0 + n):
        check_seed(s)
        try:
            obs = P.reset(s)
            while not P.done:
                m = P.mask()
                if model is not None:
                    a, _ = model.predict(obs, action_masks=m, deterministic=det)
                    a = int(a)
                else:
                    a = int(P.drv.choice(np.flatnonzero(m)))
                obs = P.step(a)
            maxlen = max(maxlen, P.t)
        except Diff as d:
            diffs.append(json.loads(str(d)))
            if not args.keep_going:
                break
        games += 1
    P.close()
    return {"case": label, "env": env, "driver": driver, "seeds": [seed0, seed0 + n - 1], "games": games,
            "result": "PASS" if not diffs else "DIFF", "diffs": diffs[:5], "steps_compared": P.steps_compared,
            "max_episode_steps": maxlen, "branches": dict(P.branch_steps), "seconds": round(time.time() - t0, 1)}


def run_scan(spec: str) -> dict:
    """Native env only (fast): play each seed with the driver, record episode length, how it ended."""
    parts = spec.split(":")
    env = parts[0]
    if parts[1] in ("ckpt", "sampled"):
        driver, rest = parts[1] + ":" + parts[2], parts[3:]
    else:
        driver, rest = parts[1], parts[2:]
    seed0, n = int(rest[0]), int(rest[1])
    nat = make_native_env(seed_prefix="W3SCAN", **FLAGS[env])
    import torch
    from sb3_contrib import MaskablePPO
    torch.set_num_threads(1)
    torch.manual_seed(seed0)
    model = MaskablePPO.load(driver.split(":", 1)[1], device="cpu")
    det = driver.startswith("ckpt:")
    rows = []
    t0 = time.time()
    for sd in range(seed0, seed0 + n):
        check_seed(sd)
        obs, _ = nat.reset(seed=sd)
        t, done, info, term, trunc = 0, False, {}, False, False
        while not done:
            a, _ = model.predict(obs, action_masks=nat.action_masks(), deterministic=det)
            obs, _, term, trunc, info = nat.step(int(a))
            t += 1
            done = term or trunc
        rows.append([sd, t, bool(term), bool(trunc), info.get("run/blinds_beaten"), bool(info.get("run/won")),
                     "run/dead_end" in info, "not_ported" in info])
    lens = [r[1] for r in rows]
    return {"case": f"scan_{env}_{Path(driver).stem}_{'det' if det else 'samp'}_{seed0}_{n}", "driver": driver,
            "games": len(rows), "max_steps": max(lens), "at_600": [r for r in rows if r[1] >= 600],
            "trunc_not_600": [r for r in rows if r[3] and r[1] < 600], "wins": sum(r[5] for r in rows),
            "not_ported": sum(r[7] for r in rows), "top10": sorted(rows, key=lambda r: -r[1])[:10],
            "seconds": round(time.time() - t0, 1), "rows": rows}


def main():
    if args.scan:
        r = run_scan(args.scan)
        json.dump({"provenance": provenance(), "results": [r]}, open(OUT / f"{r['case']}.json", "w"), indent=0)
        print(json.dumps({k: v for k, v in r.items() if k != "rows"}))
        return
    if args.list:
        print("\n".join(CASES))
        return
    results = []
    if args.natural:
        results.append(run_natural(args.natural))
    else:
        names = list(CASES) if args.cases == "all" else args.cases.split(",")
        for nm in names:
            r = run_case(nm)
            print(json.dumps({k: r[k] for k in ("case", "result", "steps_compared")}), flush=True)
            results.append(r)
    tag = "natural_" + results[0]["case"] if args.natural else ("cases_" + (args.cases if args.cases != "all" else "all"))
    out = OUT / f"{tag[:120]}.json"
    json.dump({"provenance": provenance(), "results": results}, open(out, "w"), indent=1, default=str)
    print(json.dumps([{k: r.get(k) for k in ("case", "result", "steps_compared")} for r in results], indent=0))
    bad = [r["case"] for r in results if r.get("result") != expected(r["case"])]
    if bad:
        print(f"FAIL: {len(bad)} of {len(results)} results not as expected: {bad}", file=sys.stderr)
        sys.exit(1)


def expected(case: str) -> str:
    return "DIFF" if args.expect == "auto" and case in NEGCTL else "PASS"


if __name__ == "__main__":
    main()
