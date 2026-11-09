"""Support for the Stage 2 steps 6-8 tests (py-rust023): the A gates of the ported hand_features (legacy pass),
honest_view (honest pass) and discard_menu against the 42404f6 records. No tests here (pytest collects none); run as
a script it writes the A tables for notes_678.md.

Inputs (42404f6 side, notes_12.md and notes_678.md):
- 2.1 golden records (JRU_S2DATA golden/legacy, golden/honest): per state of the copied golden walk, the converted
  snapshot, the action table, the discards_left memo, every observation key and the Python answers;
- the score-check log of the same walks (JRU_S678DATA scorecheck_MODE.jsonl.gz, stage2/build/scorecheck_py.py): per
  step, the action and info["score/*"];
- 2.2 discard walks (JRU_S2DATA discard): per hand-play state, the observation and compute_discard_menu's
  intermediates (`menu_log`);
- 2.3 fixtures (JRU_S2DATA fixtures/fixtures.jsonl.gz), recorded in the run10 env (640 actions, discard menu).

Transfer (A): `Game.from_dict(snapshot)` installed into a fresh wrapper stack by the Stage 1 test-only helper
`test_rs_support.install_game` (Stage 1 decision 7), the memo set to the record's value, then the wrapper's own
`_augment` on the installed observation. Every observation key is compared bit for bit (dtype float32, shape, value).

Every difference must be classified with the step 4 classes (`test_rs_score_support.classify`: dollar_buffer,
dna_held_copy, red_seal_held, ox_matador, crimson_stencil; plus G26 bare editions via mapping E, which the converter
already applies). A state difference is classified when (a) the port's own feature code fed 42404f6's per-combo
answers reproduces 42404f6's observation (the code is right, the difference is in the scores) and (b) every combo
whose Rust score differs is in a class. Anything else is unexplained.
"""
from __future__ import annotations

import collections
import functools
import gzip
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import test_rs_score_support as T  # noqa: E402
import test_rs_support as S  # noqa: E402

canon, rs = T.canon, T.rs
import balatro_wrappers as bw  # noqa: E402
import hand_features as hf  # noqa: E402
import honest_view as hv  # noqa: E402
import obs_compat  # noqa: E402
from hand_features import HandSummaryWrapper  # noqa: E402
from jackdaw.core import Game  # noqa: E402
from compat_env import FactoredAction  # noqa: E402

S2 = T.S2
S678 = Path(os.environ.get("JRU_S678DATA", "/tmp/jru/stage2_678"))
LEGACY_KEYS = ("hand_summary", "menu")
HONEST_KEYS = ("hand_summary", "menu", "menu_high", "menu_hidden", "global", "hand_card")
DM_KEYS = ("menu_discard", "menu_discard_ratio")


def lines(p):
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def golden_all(mode: str):
    """Every 2.1 record of the mode (also the states without answers), in file order."""
    for p in sorted((S2 / "golden" / mode).glob("s*.jsonl.gz")):
        yield from lines(p)


def stack(mode: str, actions: int = 500, prefix: str = "GOLD") -> HandSummaryWrapper:
    """The wrapper stack the records were made with: legacy (scored menu), honest (run07) or dm (run10)."""
    base = bw.RunWrapper(bw.make_base_env(seed_prefix=prefix, actions=actions))
    if mode == "legacy":
        return HandSummaryWrapper(base, scored_menu=True)
    if mode == "honest":
        return HandSummaryWrapper(base, scored_menu=True, honest=True)
    return HandSummaryWrapper(base, scored_menu=True, honest=True, discard_menu=True)


def game_of(rec) -> Game:
    return Game.from_dict(canon.from_json_compatible(rec["snap"]))


# Council round 1 (Sol objection 2): the obs_compat layer's installed-state record (exporter.obs_record, the source
# 42404f6 state's fields) for the 2.1 golden records, a sidecar per seed (stage2/build/golden_obsrec_py.py; the golden
# files themselves are unchanged). Other records carry it as `obs_record` or hold no out-of-round state.
OBSREC = Path(os.environ.get("JRU_S2OBSREC", "/tmp/jru/stage2_910/obsrec"))


@functools.lru_cache(maxsize=None)
def _golden_obsrec(mode: str, seed: int) -> dict:
    p = OBSREC / mode / f"s{seed}.jsonl.gz"
    if not p.exists():
        raise FileNotFoundError(f"{p} missing: stage2/build/golden_obsrec_py.py (notes_9_10.md, Follow-up 3)")
    return {r["step"]: r for r in lines(p)}


def obs_record_of(rec) -> dict | None:
    """The record's obs_compat installed-state record: its own `obs_record`, else the golden sidecar's (checked against
    the record's seed, step and phase), else None (the Stage 1 pass-through)."""
    if "obs_record" in rec:
        return rec["obs_record"]
    if rec.get("mode") in ("legacy", "honest") and "step" in rec and "seed" in rec:
        r = _golden_obsrec(rec["mode"], rec["seed"])[rec["step"]]
        assert r["phase"] == rec["phase"], (rec["seed"], rec["step"])
        return r["obs_record"]
    return None


def transfer(env: HandSummaryWrapper, rec, game: Game | None = None) -> dict:
    """Install the record's state into `env` (with its obs_compat record, `obs_record_of`), set the memo, and return
    the wrapper's observation."""
    game = game_of(rec) if game is None else game
    o = S.install_game(env.env, game, obs_record_of(rec))
    env.memo.value = rec["memo_discards_left"]
    env.score_check = dict.fromkeys(env.SCORE_KEYS, 0)
    return env._augment(o)  # noqa: SLF001


def table_of(env) -> list:
    return [S.fa(a) for a in env.action_table]


class FA:
    """A table entry from a record's `table` ([type, entity, cards])."""

    def __init__(self, t):
        self.action_type, self.entity_target = t[0], t[1]
        self.card_target = None if t[2] is None else tuple(t[2])


def rec_table(rec) -> list:
    return [FA(t) for t in rec["table"]]


def py_obs(rec, key) -> np.ndarray:
    return np.asarray(rec["obs"][key], dtype=np.float32)


def same(rec, obs, key) -> bool:
    a = py_obs(rec, key)
    b = np.asarray(obs[key])
    if b.dtype != np.float32:
        return False
    if "obs_shapes" in rec and list(b.shape) != rec["obs_shapes"][key]:
        return False
    return a.tobytes() == b.ravel().tobytes()


# ------------------------------------------------------------------------------------------------ classification
def classify_combo(sc, which, combo, py, d) -> tuple[list[str], str | None]:
    """(differing compared fields, class or None) for one combo, as step 4's parity (full fields)."""
    if which == "base":
        r = sc.score(combo, full=True)
    else:
        lo, hi = sc.bounds(combo, None, full=True) if not sc.tooth else sc.bounds(
            combo, {"dollars": sc.live_dollars - len(combo), "money": sc.live_dollars - len(combo)}, full=True)
        r = lo if which == "low" else hi
    bad = T.diff_fields(py, r, d)
    if not bad:
        return [], None
    return bad, T.classify(sc, which, combo, py, r, bad)


class Gate:
    """Per-key A counts plus the classified and unexplained differences."""

    def __init__(self, keys) -> None:
        self.keys = keys
        self.states = 0
        self.equal = collections.Counter()           # key -> states bit-equal
        self.classified = collections.Counter()      # (key, class) -> states
        self.unexplained: list = []
        self.extra = collections.Counter()           # free-form counters (tables, need, combos...)
        self.notes: list = []

    def table(self) -> dict:
        return {"states": self.states, "equal": {k: self.equal[k] for k in self.keys},
                "classified": {f"{k}|{c}": v for (k, c), v in sorted(self.classified.items())},
                "unexplained": self.unexplained[:50], "n_unexplained": len(self.unexplained),
                "extra": dict(sorted(self.extra.items())), "notes": self.notes[:50]}


# ------------------------------------------------------------------------------------------------ step 6: legacy
def py_scored_legacy(rec):
    a = rec["answers"]
    if a is None:
        return None
    return a["need"], [(tuple(c["combo"]), int(c["score"]["total"]), str(c["score"]["hand_type"])) for c in a["combos"]]


def table_class(rec, rt: list) -> str | None:
    """Why a transferred state's table differs from 42404f6's, in the Stage 1 classes, or None:
    - "subsample": the same entries per action type count, a hand over the 218-combo budget (8 cards), so the
      table generator's draw picked other combos (the generator state is the env's, not part of the snapshot);
    - "aura": only PickPackCard / UseConsumable entries differ and an Aura is offered (Stage 1 edit (c))."""
    def key(t):
        return (t[0], t[1], None if t[2] is None else tuple(t[2]))
    a, b = [key(t) for t in rec["table"]], [key(t) for t in rt]
    only = set(a) ^ set(b)
    types = {t[0] for t in only}
    hand = rec["snap"]["areas"]["hand"]
    if len(a) == len(b) and collections.Counter(t[0] for t in a) == collections.Counter(t[0] for t in b) \
            and types <= {0, 1} and len(hand) > 8:
        return "subsample"
    offered = [c["center"] for c in (rec["snap"].get("pack") or {}).get("cards", []) or []] + \
        [c["center"] for c in rec["snap"]["areas"].get("pack_cards", []) or []] + \
        [c["center"] for c in rec["snap"]["areas"].get("consumables", []) or []]
    if types <= {11, 14} and "c_aura" in offered:
        return "aura"
    return None


def check_table(env, rec, g: Gate) -> list:
    """Compare the Rust table with the record's; on a classified difference return the record's table (so the menus
    are compared on the slots 42404f6 used), else the env's."""
    rt = table_of(env)
    if rt == rec["table"]:
        g.extra["table_equal"] += 1
        return env.action_table
    cls = table_class(rec, rt)
    g.extra[f"table_class|{cls}"] += 1
    if cls is None:
        g.unexplained.append((T.rid(rec), "table", {}))
    return rec_table(rec)


def legacy_record(env, rec, g: Gate) -> None:
    game = game_of(rec)
    obs = transfer(env, rec, game)
    g.states += 1
    tab = check_table(env, rec, g)
    if tab is not env.action_table:
        obs["menu"] = hf.compute_menu(tab, hf.score_structural(env.cache, env.cache.phase), env.menu_size)
    a = rec["answers"]
    combo_classes: dict = {}
    if a is not None:
        scored = hf.score_structural(env.cache, env.cache.phase)
        g.extra["need_equal"] += scored[0] == a["need"]
        g.extra["combo_list_equal"] += [list(c) for c, _, _ in scored[1]] == [c["combo"] for c in a["combos"]]
        sc = rs.Scorer(game, view="legacy")
        hand = list(game.hand)
        for (combo, total, htype), cb in zip(scored[1], a["combos"]):
            g.extra["combos"] += 1
            g.extra["combo_total_type_equal"] += (total, htype) == (int(cb["score"]["total"]), str(cb["score"]["hand_type"]))
            bad, cls = classify_combo(sc, "base", combo, cb["score"], sc._d)  # noqa: SLF001
            if bad:
                combo_classes[tuple(combo)] = cls
                g.extra[f"combo_class|{cls}"] += 1
            else:
                g.extra["combo_fields_equal"] += 1
            g.extra["mismatch_reasons_equal"] += rs.mismatch_reasons(game, [hand[i] for i in combo]) == cb["mismatch_reasons"]
    py_sc = py_scored_legacy(rec)
    for key in LEGACY_KEYS:
        if same(rec, obs, key):
            g.equal[key] += 1
            continue
        # the port's code on 42404f6's answers must give 42404f6's observation; the differing combos must be classified
        if key == "hand_summary":
            local = hf.features_from(game.deck, [rs_adapt(c) for c in game.hand] if py_sc else [], py_sc)
        else:
            local = hf.compute_menu(tab, py_sc, env.menu_size)
        code_ok = local.tobytes() == py_obs(rec, key).tobytes()
        classes = set(combo_classes.values())
        if code_ok and classes and None not in classes:
            for c in classes:
                g.classified[key, c] += 1
        else:
            g.unexplained.append((T.rid(rec), key, {"code_ok": code_ok, "combo_classes": {str(k): v for k, v in combo_classes.items()}}))


def rs_adapt(c):
    from rust_view import adapt
    return adapt(c)


@functools.lru_cache(maxsize=None)
def legacy_gate() -> Gate:
    rs.set_rng_mode("copy")
    g = Gate(LEGACY_KEYS)
    env = stack("legacy")
    for rec in golden_all("legacy"):
        legacy_record(env, rec, g)
    return g


# ------------------------------------------------------------------------------------------------ step 7: honest
def py_bounds(answers):
    if answers is None:
        return None
    return answers["need"], [(tuple(c["combo"]), int(c["low"]["total"]), int(c["high"]["total"]), str(c["low"]["hand_type"]))
                             for c in answers["combos"]]


def base_obs_diff(rec, obs, key) -> list[int]:
    """Flat indices where the base observation key differs."""
    a, b = py_obs(rec, key), np.asarray(obs[key], dtype=np.float32).ravel()
    if a.shape != b.shape:
        return [-1]
    return np.flatnonzero(a.view(np.uint32) != b.view(np.uint32)).tolist()


def honest_record(env, rec, g: Gate, keys=HONEST_KEYS) -> dict:
    """One honest (or run10) record: transfer, the six honest keys (plus DM_KEYS when `keys` has them), the per-combo
    low and high fields, need, visible, honest_mismatch_reasons. Returns the observation (for step 8)."""
    game = game_of(rec)
    obs = transfer(env, rec, game)
    g.states += 1
    tab = check_table(env, rec, g)
    a = rec.get("answers", rec.get("honest"))
    bounds = hv.score_bounds(env.cache, env.cache.phase)
    if tab is not env.action_table:
        obs["menu"], obs["menu_high"], obs["menu_hidden"] = hv.compute_honest_menus(tab, bounds, list(game.hand), env.menu_size)
    combo_classes: dict = {}
    if a is not None:
        g.extra["need_equal"] += bounds[0] == a["need"]
        g.extra["visible_equal"] += hv.player_view(env.cache)[1] == a["visible"]
        g.extra["combo_list_equal"] += [list(c) for c, *_ in bounds[1]] == [c["combo"] for c in a["combos"]]
        g.extra["honest_mismatch_reasons_equal"] += hv.honest_mismatch_reasons(env.cache) == a["honest_mismatch_reasons"]
        if a["combos"]:
            sc = rs.Scorer(game, view="honest")
            for (combo, lo, hi, ht), cb in zip(bounds[1], a["combos"]):
                g.extra["combos"] += 1
                g.extra["combo_low_high_type_equal"] += (lo, hi, ht) == (int(cb["low"]["total"]), int(cb["high"]["total"]),
                                                                         str(cb["low"]["hand_type"]))
                for which in ("low", "high"):
                    bad, cls = classify_combo(sc, which, tuple(cb["view_combo"]), cb[which], sc._d)  # noqa: SLF001
                    if bad:
                        combo_classes[(which, tuple(combo))] = cls
                        g.extra[f"combo_{which}_class|{cls}"] += 1
                    else:
                        g.extra[f"combo_{which}_fields_equal"] += 1
    pb = py_bounds(a)
    hand = list(game.hand)
    for key in keys:
        if key in DM_KEYS:
            continue                                   # step 8: discard_fixture_gate classifies these from the log
        if same(rec, obs, key):
            g.equal[key] += 1
            continue
        if key in ("global", "hand_card"):
            # no class for `global` (council round 1: the `obs_compat_installed` class is removed; the layer is
            # seeded with the source state's record on install, so every column must be equal)
            cols = base_obs_diff(rec, obs, key)
            g.unexplained.append((T.rid(rec), key, {"phase": rec["phase"], "columns": cols[:40]}))
            continue
        if key == "hand_summary":
            local = hv.compute_honest_features(env.cache, env.cache.phase, pb)
        else:
            local = dict(zip(("menu", "menu_high", "menu_hidden"), hv.compute_honest_menus(tab, pb, hand, env.menu_size)))[key]
        code_ok = local.tobytes() == py_obs(rec, key).tobytes()
        classes = set(combo_classes.values())
        if code_ok and classes and None not in classes:
            for c in classes:
                g.classified[key, c] += 1
        else:
            g.unexplained.append((T.rid(rec), key, {"code_ok": code_ok, "combo_classes": {str(k): v for k, v in combo_classes.items()}}))
    return obs, tab


@functools.lru_cache(maxsize=None)
def honest_gate() -> Gate:
    rs.set_rng_mode("copy")
    g = Gate(HONEST_KEYS)
    env = stack("honest")
    for rec in golden_all("honest"):
        honest_record(env, rec, g)
    return g


# ------------------------------------------------------------------------------------------------ step 8: discard menu
class MenuLog:
    """Instruments the ported discard_menu as discard_py.instrumented instrumented 42404f6's: a numpy shim whose
    default_rng logs its seed and every `choice`, plus wraps of _state_seed, keep_sets, best_low and the per-combo low
    total (`_low_total`, 42404f6's `_score_frozen` inside best_low). Entries in 42404f6's form (`menu_log`)."""

    def __init__(self) -> None:
        import discard_menu as dm
        self.dm, self.log = dm, []
        self.side: dict = {}             # log index of a best_low_hand entry -> (live, the drawn hand's cards)
        self.real = (dm.np, dm._state_seed, dm.keep_sets, dm.best_low, dm._low_total)  # noqa: SLF001

    @staticmethod
    def card_id(c):
        from rust_view import adapt
        a = adapt(c)
        return [a.card_key, a.center_key]

    def __enter__(self):
        dm, log = self.dm, self.log
        real_np, real_seed, real_keep, real_best, real_low = self.real

        class Rec:
            def __init__(self, seed):
                self.g = np.random.default_rng(seed)
                log.append(["rng_seed", int(seed)])

            def choice(self, *a, **k):
                out = self.g.choice(*a, **k)
                log.append(["choice", [int(x) for x in out]])
                return out

        class Shim:
            random = type("R", (), {"default_rng": Rec})

            def __getattr__(self, name):
                return getattr(np, name)

        def state_seed(hand, deck, need, gs):
            v = real_seed(hand, deck, need, gs)
            log.append(["state_seed", int(v), {"hand": [self.card_id(c) for c in hand], "deck_len": len(deck), "need": need,
                                              "hands_left": int(gs.get("hands_left", 0)),
                                              "discards_left": int(gs.get("discards_left", 0))}])
            return v

        def keep_sets(hand, best):
            out = real_keep(hand, best)
            log.append(["keep_sets", [list(k) for k in out], list(best)])
            return out

        def best_low(live, hand):
            self.side[len(log)] = (live, list(hand))
            log.append(["best_low_hand", [self.card_id(c) for c in hand]])
            v = real_best(live, hand)
            log.append(["best_low", int(v)])
            return v

        def low_total(scorer, combo):
            v = real_low(scorer, combo)
            log.append(["combo_low", list(combo), int(v)])
            return v

        dm.np, dm._state_seed, dm.keep_sets, dm.best_low, dm._low_total = Shim(), state_seed, keep_sets, best_low, low_total  # noqa: SLF001
        return self

    def __exit__(self, *exc):
        self.dm.np, self.dm._state_seed, self.dm.keep_sets, self.dm.best_low, self.dm._low_total = self.real  # noqa: SLF001

    def take(self) -> list:
        out, self.log[:] = list(self.log), []
        self.last_side, self.side = self.side, {}
        return out


def log_kinds(log) -> collections.Counter:
    return collections.Counter(e[0] for e in log)


def compare_log(py_log, rs_log, g: Gate, rid) -> list:
    """Entry by entry; returns the differing entries [(i, py, rs)]."""
    out = []
    for i in range(max(len(py_log), len(rs_log))):
        a = py_log[i] if i < len(py_log) else None
        b = json.loads(json.dumps(rs_log[i])) if i < len(rs_log) else None
        kind = (a or b)[0]
        if a == b:
            g.extra[f"log_equal|{kind}"] += 1
        else:
            g.extra[f"log_differs|{kind}"] += 1
            out.append((i, a, b))
    return out


DM_OBS_KEYS = HONEST_KEYS + DM_KEYS


@functools.lru_cache(maxsize=None)
def discard_walk_gate(actions: int) -> Gate:
    """2.2: native lockstep replay of the discard walks (the frozen discard_fixture.py random policy, per seed
    default_rng(seed) over the mask's legal indices; seeds 11-40 and 751301-751330) through the ported run10 stack
    (evaluate.make_env(discard_menu=True, actions=A)). At every recorded hand-play state: the hand, the memo, every
    observation key and the discard menu's intermediates, against 42404f6's."""
    from evaluate import make_env
    rs.set_rng_mode("copy")
    g = Gate(tuple(DM_OBS_KEYS) + ("memo", "hand", "menu_log"))
    env = make_env(discard_menu=True, actions=actions)
    seeds = [*range(11, 41), *range(751301, 751331)]
    with MenuLog() as ml:
        for seed in seeds:
            recs = {r["step"]: r for r in lines(S2 / "discard" / f"a{actions}_s{seed}.jsonl.gz")}
            rng = np.random.default_rng(seed)
            ml.take()
            obs, _ = env.reset(seed=seed)
            step, done = 0, False
            while not done and step <= max(recs):
                log = ml.take()
                if step in recs:
                    r = recs[step]
                    g.states += 1
                    game = env.cache.game
                    hand_ok = [c.front for c in game.hand] == [c["front"] for c in r["snap"]["areas"]["hand"]]
                    g.equal["hand"] += hand_ok
                    g.equal["memo"] += env.memo.value == r["memo_discards_left"]
                    for key in DM_OBS_KEYS:
                        if same(r, obs, key):
                            g.equal[key] += 1
                        else:
                            g.unexplained.append((f"{seed}:{step}", key, base_obs_diff(r, obs, key)[:20]))
                    d = compare_log(r["menu_log"], log, g, (seed, step))
                    if d:
                        g.unexplained.append((f"{seed}:{step}", "menu_log", d[:5]))
                    else:
                        g.equal["menu_log"] += 1
                    g.extra["nonzero_menu"] += bool(np.any(obs["menu_discard"]) or np.any(obs["menu_discard_ratio"]))
                    g.extra["memo_absent"] += r["memo_discards_left"] is None
                    for k, v in log_kinds(log).items():
                        g.extra[f"entries|{k}"] += v
                a = int(rng.choice(np.flatnonzero(env.action_masks())))
                obs, _, term, trunc, _ = env.step(a)
                done, step = term or trunc, step + 1
    return g


def fixture_records():
    return list(lines(S2 / "fixtures" / "fixtures.jsonl.gz"))


def classify_low_entry(live, hand, combo, py_total) -> str | None:
    """A drawn hand's combo whose low total differs from 42404f6's, by the step 4 classes that a total alone can show:
    dollar_buffer (the swap board with the in-hand dollar sources switched off gives 42404f6's total) and
    crimson_stencil (Crimson Heart, a debuffed joker, Stencil or Swashbuckler)."""
    sc = rs.Scorer(live, hand=hand, view="discard")
    d = sc._d  # noqa: SLF001
    keys = {j["center"] for j in d["areas"]["jokers"] if not j.get("debuff")}
    blind = (d.get("blind") or {}).get("key")
    if keys & rs.DOLLAR_JOKERS and int(sc.switched_off(tuple(combo), "low").total) == int(py_total):
        return "dollar_buffer"
    if blind == "bl_final_heart" and any(j.get("debuff") for j in d["areas"]["jokers"]) \
            and keys & {"j_stencil", "j_swashbuckler"}:
        return "crimson_stencil"
    return None


def classify_log(diffs, side, rec_classes) -> tuple[set, list]:
    """Classes of the differing log entries, and the entries left unexplained. A combo_low difference is classified
    by `classify_low_entry`; best_low / choice / best_low_hand differences that follow from it (a best value that moved
    with a classified combo) are counted under that combo's class; keep_sets with another `best` argument follow from
    the honest bounds (classified in the honest keys, `rec_classes`)."""
    classes, left = set(), []
    by_index = dict(side)
    for i, a, b in diffs:
        kind = (a or b)[0]
        if kind == "combo_low":
            j = max((k for k in by_index if k < i), default=None)
            if j is None:
                left.append((i, a, b))
                continue
            live, hand = by_index[j]
            cls = classify_low_entry(live, hand, b[1], a[2])
            if cls is None:
                left.append((i, a, b))
            else:
                classes.add(cls)
        elif kind == "best_low" and classes:
            continue
        elif kind == "keep_sets" and a is not None and b is not None and a[1] == b[1] and rec_classes:
            classes |= rec_classes
        else:
            left.append((i, a, b))
    return classes, left


@functools.lru_cache(maxsize=None)
def discard_fixture_gate() -> Gate:
    """2.3: every hand-built fixture transferred into the run10 stack (640 actions): the honest keys, the per-combo low
    and high fields (honest_record), the two discard keys and the intermediates."""
    rs.set_rng_mode("copy")
    g = Gate(tuple(DM_OBS_KEYS) + ("menu_log",))
    env = stack("dm", 640, "EVAL")
    with MenuLog() as ml:
        import discard_menu as dm
        for rec in fixture_records():
            ml.take()
            n_before = collections.Counter(g.classified)
            obs, tab = honest_record(env, rec, g, DM_OBS_KEYS)
            if tab is not env.action_table:              # a classified table difference: 42404f6's slots
                ml.take()
                cache = env.cache
                obs["menu_discard"], obs["menu_discard_ratio"] = dm.compute_discard_menu(
                    cache, cache.phase, hv.score_bounds(cache, cache.phase), tab, env.menu_size, env.discard_draws, memo=env.memo)
            log = ml.take()
            side = ml.last_side
            rec_classes = {c for (k, c), v in g.classified.items() if v > n_before[k, c] and k in HONEST_KEYS}
            d = compare_log(rec["menu_log"], log, g, rec["id"])
            classes, left = classify_log(d, side, rec_classes)
            if not d:
                g.equal["menu_log"] += 1
            elif left:
                g.unexplained.append((rec["id"], "menu_log", left[:5]))
            else:
                for c in classes:
                    g.classified["menu_log", c] += 1
            for key in DM_KEYS:
                if same(rec, obs, key):
                    g.equal[key] += 1
                elif d and not left and classes:
                    for c in classes:
                        g.classified[key, c] += 1
                else:
                    g.unexplained.append((rec["id"], key, {"log_left": left[:3]}))
            g.extra["nonzero_menu"] += bool(np.any(obs["menu_discard"]) or np.any(obs["menu_discard_ratio"]))
            for k, v in log_kinds(log).items():
                g.extra[f"entries|{k}"] += v
    return g


# ------------------------------------------------------------------------------------------------ score check replay
def scorecheck_rows(mode: str) -> dict:
    return {(r["seed"], r["step"]): r for r in lines(S678 / f"scorecheck_{mode}.jsonl.gz")}


@functools.lru_cache(maxsize=None)
def scorecheck_replay(mode: str) -> dict:
    """For every walk step whose pre-state is a hand-play record and whose action is a PlayHand: install the pre-state,
    step the walk's action through the ported wrapper, and compare `score/last` and the counter that moved with
    42404f6's log."""
    rs.set_rng_mode("copy")
    rows = scorecheck_rows(mode)
    recs = {(r["seed"], r["step"]): r for r in golden_all(mode)}
    env = stack(mode)
    out = collections.Counter()
    diffs = []
    for (seed, t), row in sorted(rows.items()):
        pre = recs.get((seed, t - 1))
        if pre is None or pre["phase"] != hf.PLAYING_PHASE:
            continue
        if pre["table"][row["action"]][0] != hf.PLAY_HAND_TYPE:
            continue
        transfer(env, pre)
        if table_of(env) != pre["table"]:
            # a classified table difference (subsample draw): step the walk's action on 42404f6's table
            assert table_class(pre, table_of(env)) is not None, (seed, t)
            env.unwrapped._action_table = [FactoredAction(action_type=a[0], entity_target=a[1],  # noqa: SLF001
                                                          card_target=None if a[2] is None else tuple(a[2]))
                                           for a in pre["table"]]
            out["table_from_record"] += 1
        _, _, _, _, info = env.step(row["action"])
        py_last = row["info"].get("score/last")
        rs_last = info.get("score/last")
        out["plays"] += 1
        if py_last is None and rs_last is None:
            out["unchecked_both"] += 1
            continue
        out["checked_py"] += py_last is not None
        out["checked_rs"] += rs_last is not None
        rs_last_j = None if rs_last is None else json.loads(json.dumps(rs_last))
        if rs_last_j == py_last:
            out["last_equal"] += 1
        else:
            diffs.append(((seed, t), py_last, rs_last_j))
        moved = [k for k, v in env.score_check.items() if v]
        out["moved|" + ",".join(moved)] += 1
    return {"counts": dict(out), "diffs": diffs}


# ------------------------------------------------------------------------------------------------ edits for the ported tests
# 42404f6's tests edit the live state in place (create_joker, set_ability, facing, probabilities). On Rust each edit is
# to_dict -> edit -> `Game.replace_state` (same phase) on the live game, then the Stage 1 test-only `install_game`
# rebuilds the table and the base observation, and the wrapper's `_augment` the features.
@functools.lru_cache(maxsize=None)
def _joker_template(key: str) -> dict:
    from jackdaw.core import GameBuilder
    return GameBuilder(seed="757999").joker(key).build().to_dict()["areas"]["jokers"][0]


@functools.lru_cache(maxsize=None)
def _enhancement_template(key: str) -> tuple[str, dict]:
    from jackdaw.core import GameBuilder
    g = GameBuilder(seed="757998").select_blind().build()
    sid = g.debug_add("H_A", enhancement=key)
    c = next(c for a in ("hand", "deck") for c in g.to_dict()["areas"][a] if c["sort_id"] == sid)
    return c["center"], c["ability"]


def new_sort_id(d: dict) -> int:
    sid = int(d["sim"]["next_sort_id"])
    d["sim"]["next_sort_id"] = sid + 1
    return sid


def set_jokers(d: dict, keys) -> None:
    """The jokers `keys` (fresh, editionless) in place of the run's (42404f6: raw["jokers"] = [create_joker(k)...])."""
    out = []
    for k in keys:
        j = json.loads(json.dumps(_joker_template(k)))
        j["sort_id"] = new_sort_id(d)
        out.append(j)
    d["areas"]["jokers"] = out


def enhance(card: dict, key: str) -> None:
    """42404f6's `card.set_ability(key)` on a snapshot card dict."""
    center, ability = _enhancement_template(key)
    card["center"] = center
    card["ability"] = {**json.loads(json.dumps(ability)), "perma_bonus": card["ability"].get("perma_bonus", 0)}


def edit_live(env: HandSummaryWrapper, fn) -> dict:
    """Edit the live run's snapshot with `fn(d)` in place and return the wrapper's observation of the edited state."""
    game = env.cache.game
    d = game.to_dict()
    fn(d)
    game.replace_state(d)
    o = S.install_game(env.env, game)
    return env._augment(o)  # noqa: SLF001


def install(env: HandSummaryWrapper, game) -> dict:
    """Install a built game (GameBuilder) into the stack; the wrapper's observation of it."""
    o = S.install_game(env.env, game)
    env.memo.reset()
    return env._augment(o)  # noqa: SLF001


def to_hand(env):
    """Step SelectBlind; the observation after it."""
    sel = next(i for i, a in enumerate(env.action_table) if int(a.action_type) == 2)
    return env.step(sel)[0]


def slot_of(env, combo) -> int:
    return next(i for i, fa in enumerate(env.action_table)
                if int(fa.action_type) == 0 and tuple(fa.card_target) == tuple(combo))


def play(env, combo) -> int:
    """Play `combo` through the stack; the engine's total."""
    env.step(slot_of(env, combo))
    return int(env.cache.game.last_score.total)


if __name__ == "__main__":          # the A tables for notes_678.md
    which = sys.argv[1] if len(sys.argv) > 1 else "legacy"
    path = S678 / f"gate_{which}.json"
    if which == "legacy":
        res = {"legacy": legacy_gate().table(), "scorecheck": scorecheck_replay("legacy")}
    elif which == "dm":
        res = {"walk_640": discard_walk_gate(640).table(), "walk_500": discard_walk_gate(500).table(),
               "fixtures": discard_fixture_gate().table()}
    elif which == "dm_fixtures":
        res = {"fixtures": discard_fixture_gate().table()}
    elif which == "honest":
        res = {"honest": honest_gate().table(), "scorecheck": scorecheck_replay("honest")}
    else:
        raise SystemExit(f"unknown table {which}")
    path.write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str)[:4000])
