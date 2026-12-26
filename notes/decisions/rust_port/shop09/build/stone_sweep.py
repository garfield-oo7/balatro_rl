"""shop09 Stone preview sweep: runtime regression evidence for the static Stone audit (plan section 2, "Preview
fail-closed"; notes/decisions/rust_port/shop09/stone_audit.md).

For every joker key the engine knows (the `j_` keys with set "Joker" in the jackdaw wheel's `engine/data/centers.json`,
cross-checked against the vendored `native/third_party/jackdaw/crates/jackdaw-data/src/generated.rs`), build pairs of
states A and B that differ only in a Stone card's hidden base (rank and suit, copied from a donor card with
`shop09_support.rebase`) and compare them on obs v2:

- **real run**: every observation key, the action table and the mask must be identical for every joker;
- **probe run**: `public_view.STONE_SUPPRESS` patched to an empty frozenset (the only patch), compared again; the
  jokers whose pair now differs are the probe-sensitive set, required to be a subset of {j_vampire, j_midas_mask}.
  For a joker outside the set the probe and the real run are the same computation (the gate is off for it either way);
  the probe adds information only for the set members, where it is the positive control.

Common setup: no gated boss, no face-down card, no Amber Acorn; hand play (selecting_hand); the jokers are debug-added
after the prefix steps, so the board is exactly the variant's board and blind-select effects never run. Both members
get the same public blind target `HIGH_NEED` (the snapshot's `blind.chips`), so the menus stay below their 3x clip and
the discard trials run (they are skipped once the best play already beats the blind).

Variants (A: the Stone keeps the card's own base; B: one state per target base in `BASES`, all 13 ranks and 4 suits):
  a1       first hand (SELECT only, no play yet): one Stone at hand[0] of the mixed hand, J alone; the discard menu is
           off before the first play, so this checks the play previews of first-hand jokers (DNA, Sixth Sense)
  a        after one played hand: one Stone at hand[0], J alone
  b        one Stone in the draw pile only (none in hand), J alone; any difference must come from the discard draws
           (its deal is the first in DEALS where the Vampire probe differs, so the draws hit the Stone)
  b_many   every second plain draw-pile card a Stone (none in hand), J alone; B gives each the farthest-nominal donor
  c        (a) plus Pareidolia right of J: the Midas route
  d        (a) plus Blueprint left of J: copy dispatch
On the native route (`--route nat`): the real run of variant a for every joker and every base, the board check after
the add-then-sync path, and Python v2 = native v2 on member A (the companion Python route in the same venv).

Deals: prefix S9W, deals 909850-909899 (non-panel; 909800-909840 are used by tests/test_shop09_native.py).

Usage (Mac; never on the Linux box):
    ~/jru/venvs/py-rust023/bin/python -I notes/decisions/rust_port/shop09/build/stone_sweep.py --route py \
        --workers 6 --out /tmp/sweep_py.json
    ~/jru/shop09_work/clean3/venv/bin/python -I -B notes/decisions/rust_port/shop09/build/stone_sweep.py --route nat \
        --workers 6 --out /tmp/sweep_nat.json
    <either python> -I notes/decisions/rust_port/shop09/build/stone_sweep.py --merge /tmp/sweep_py.json \
        /tmp/sweep_nat.json --out notes/decisions/rust_port/shop09/build/stone_sweep_result.json
Options: --jokers j_a j_b (a subset), --variants a b, --fresh-prefix (replay setup for every member).
Exit status 1 when a requirement fails (a FINDING).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "scripts"))

PREFIX = "S9W"
DEALS = range(909850, 909900)
VARIANTS = ("a1", "a", "b", "b_many", "c", "d")
HAND_VARIANTS = ("a1", "a", "c", "d")
SET = frozenset({"j_vampire", "j_midas_mask"})
HIGH_NEED = 10_000
SUITS = ("Hearts", "Diamonds", "Clubs", "Spades")
#: the B bases: every rank 2..14 once, the suits cycling, so all 13 ranks, all 4 suits and the faces appear
BASES = tuple((rank, SUITS[k % 4]) for k, rank in enumerate(range(2, 15)))
#: keys that only the discard draws feed when no Stone is in the hand (variant b): hand_summary's score fields and the
#: play menus come from the hand's own candidates (honest_view.compute_honest_features_v2), the discard menus from the
#: draw trials (public_view.compute_discard_menu_v2)
DISCARD_KEYS = frozenset({"menu_discard", "menu_discard_ratio"})
VENDORED = ROOT / "native/third_party/jackdaw/crates/jackdaw-data/src/generated.rs"


# ------------------------------------------------------------------------------------------------ joker list
def wheel_jokers() -> tuple[list[str], str]:
    import jackdaw
    p = Path(jackdaw.__file__).resolve().parent / "engine/data/centers.json"
    centers = json.loads(p.read_text())
    keys = sorted(k for k, v in centers.items() if k.startswith("j_") and v.get("set") == "Joker")
    return keys, str(p)


def vendored_jokers() -> list[str]:
    if not VENDORED.exists():
        return []
    return sorted(set(re.findall(r'key: "(j_[a-z0-9_]+)"', VENDORED.read_text())))


# ------------------------------------------------------------------------------------------------ routes (prefix S9W)
def _py_route_class():
    import shop09_support as S

    class SweepPy(S.PyRoute):
        """shop09_support.PyRoute with the sweep's seed prefix (PyRoute hard-codes S9H)."""

        def __init__(self, version: str = "v2"):
            from balatro_wrappers import run_wrapper_of
            from evaluate import make_env
            self.version = version
            self.env = make_env(seed_prefix=PREFIX, **S.FLAGS, obs_version=version)
            self.rw = run_wrapper_of(self.env)
            self.base = self.rw.env
            self.hs = self.env.env
            self.sw = self.env
    return SweepPy


def _nat_route_class():
    import shop09_support as S
    SweepPy = _py_route_class()

    class SweepNat(S.NatRoute):
        """shop09_support.NatRoute with the sweep's seed prefix; the companion Python route runs the setup ops."""

        def __init__(self, version: str = "v2"):
            from native_env import make_native_env
            self.version = version
            self.env = make_native_env(seed_prefix=PREFIX, **S.FLAGS, obs_version=version)
            self.nat = self.env.native
            self.py = SweepPy(version)
            self.syncs = 0
    return SweepNat


def _sync(route):
    """After debug-adds on the companion: push its snapshot into the native env (NatRoute only; no-op on Python)."""
    if hasattr(route, "nat"):
        route._sync()  # noqa: SLF001


# ------------------------------------------------------------------------------------------------ fixtures
def steps(variant: str) -> list:
    import shop09_support as S
    return [("step", S.SELECT)] if variant == "a1" else [("step", S.SELECT), ("step", S.PLAY)]


def deal_ok(r, obs, variant: str) -> bool:
    import public_view as pv
    if obs is None or "selecting_hand" not in str(r.game.phase).lower():
        return False
    hand = list(r.game.hand)
    if any(c.face_down for c in hand) or len(hand) < 5 or any(pv.is_stone(c) for c in hand):
        return False
    return variant == "a1" or bool(obs["menu_discard_ratio"].any())


def base_deal(route, variant: str = "a") -> int:
    """The first deal in DEALS where, after the variant's steps and with no joker, hand play goes on with no Stone or
    face-down card in hand and (after a play) the discard trials ran."""
    import shop09_support as S
    return S.find_deal(route, DEALS, steps(variant), lambda r, o: deal_ok(r, o, variant))


def _nominal(c: dict) -> float:
    b = c["base"]
    return float(b["nominal"]) if "nominal" in b else float(min(int(b["id"]), 10) if int(b["id"]) <= 13 else 11)


def _plain_cards(d: dict, skip: dict | None = None) -> list:
    import shop09_support as S
    return [c for c in S.area(d, "deck") + S.area(d, "discard") + S.area(d, "hand")
            if c is not skip and c["center"] != "m_stone"]


def far_donor(d: dict, card: dict) -> dict:
    """A plain card with another rank and suit than `card` and the largest nominal-chip difference (first on ties):
    rank 10 and King both give 10 chips, so an equal-nominal donor hides a Vampire or Midas read (first trial)."""
    pool = [c for c in _plain_cards(d, card)
            if c["base"]["id"] != card["base"]["id"] and c["base"]["suit"] != card["base"]["suit"]]
    if not pool:
        raise LookupError("no donor card")
    return max(pool, key=lambda c: abs(_nominal(c) - _nominal(card)))


def base_donor(d: dict, card: dict, rank: int, suit: str) -> dict | None:
    """A plain card (not `card`) whose base is `rank` of `suit`; None when no such card exists."""
    for c in _plain_cards(d, card):
        if int(c["base"]["id"]) == rank and c["base"]["suit"] == suit:
            return c
    return None


def _high(d: dict) -> dict:
    d["blind"]["chips"] = HIGH_NEED
    return d


def _targets(d: dict, variant: str) -> list:
    """The cards the variant turns to Stone (in the A state)."""
    import shop09_support as S
    if variant in HAND_VARIANTS:
        return [S.area(d, "hand")[0]]
    deck = S.area(d, "deck")
    plain = [c for c in deck if c["center"] == "c_base"]
    return plain[::2] if variant == "b_many" else plain[len(plain) // 2: len(plain) // 2 + 1]


def edit_a(variant: str):
    def f(d):
        import shop09_support as S
        for c in _targets(d, variant):
            S.stone(c)
        return _high(d)
    return f


def edit_b(variant: str, base: tuple | None):
    """B: the A state with the Stone(s) rebased: to `base` (rank, suit), or (base None) each to its far donor."""
    def f(d):
        import shop09_support as S
        cards = _targets(d, variant)
        donors = [far_donor(d, c) if base is None else base_donor(d, c, *base) for c in cards]   # chosen before stoning
        if any(x is None for x in donors):
            raise LookupError(f"no card with base {base}")
        for c in cards:
            S.stone(c)
        for c, x in zip(cards, donors):
            S.rebase(c, x)
        return _high(d)
    return f


def board(variant: str, joker: str) -> list[str]:
    if variant == "c":
        return [joker, "j_pareidolia"]
    if variant == "d":
        return ["j_blueprint", joker]
    return [joker]


def b_targets(variant: str) -> list:
    return [None] if variant == "b_many" else list(BASES)


def fixture(variant: str, joker: str, deal: int, base: tuple | None):
    import shop09_support as S
    prefix = steps(variant) + [("add", k) for k in board(variant, joker)] + [("call", _sync)]
    return S.Fixture(f"{variant}:{joker}:{base}", deal, prefix, edit_a(variant), edit_b(variant, base))


# ------------------------------------------------------------------------------------------------ one variant
def _member_facts(route, m: dict) -> dict:
    snap = route.snap()
    return {"board": [j.get("center") for j in snap["areas"]["jokers"]],
            "phase": str(route.game.phase),
            "stones_hand": sum(c["center"] == "m_stone" for c in snap["areas"]["hand"]),
            "stones_deck": sum(c["center"] == "m_stone" for c in snap["areas"]["deck"]),
            "a_base": [[int(c["base"]["id"]), c["base"]["suit"]] for c in snap["areas"]["hand"][:1]],
            # score channels on: the play menu, or hand_summary[46] (best upper bound) when a 13-card hand (Turtle
            # Bean) has no candidate play in its action table, so the play menu is empty
            "scores_on": bool(m["obs"]["menu"].any() or m["obs"]["hand_summary"][46] > 0),
            "menu_scores_on": bool(m["obs"]["menu"].any()),
            "discard_ran": bool(m["obs"]["menu_discard_ratio"].any())}


def _member_from_snapshot(route, s0_text: str, edit) -> dict:
    """Decode a private tree for each edit. Both routes reseed the action table on injection."""
    import numpy as np
    obs = route.inject(json.dumps(edit(json.loads(s0_text))))
    return {"obs": {k: np.asarray(v).copy() for k, v in obs.items()}, "table": route.table(), "mask": route.mask().copy()}


def run_variant(route, variant: str, joker: str, deal: int, *, fresh_prefix: bool = False) -> dict:
    """A once, then each B; returns the union of differing keys, per-base diffs (non-empty only), skipped bases and
    A's facts."""
    import shop09_support as S
    fx0 = fixture(variant, joker, deal, None)
    if fresh_prefix:
        a = S.member(route, fx0, "a")
    else:
        # Only these hand-play edits share setup. Injection overwrites ObsCompat's last hand
        # and never steps the discard memo. The probe starts its own prefix.
        S.run_prefix(route, fx0)
        s0_text = route.nat.snapshot() if hasattr(route, "nat") else route.game._g.snapshot()
        a = _member_from_snapshot(route, s0_text, fx0.edit_a)
    facts = _member_facts(route, a)
    keys: set[str] = set()
    per_base: dict[str, dict] = {}
    skipped: dict[str, str] = {}
    n = 0
    for base in b_targets(variant):
        if variant in HAND_VARIANTS and base is not None and list(base) == facts["a_base"][0]:
            skipped[str(base)] = "A's own base (B would equal A)"
            continue
        fx = fixture(variant, joker, deal, base)
        try:
            b = S.member(route, fx, "b") if fresh_prefix else _member_from_snapshot(route, s0_text, fx.edit_b)
        except LookupError as e:
            skipped[str(base)] = str(e)
            continue
        n += 1
        d = S.diff(a, b)
        if d:
            keys |= set(d)
            per_base[str(base)] = d
    return {"keys": sorted(keys), "per_base": per_base, "bases_compared": n, "bases_skipped": skipped,
            "facts": facts, "a": a}


def run_probe(route, variant, joker, deal, *, fresh_prefix: bool = False) -> dict:
    """run_variant with public_view.STONE_SUPPRESS empty (the only patch); restored afterwards."""
    import public_view as pv
    saved = pv.STONE_SUPPRESS
    pv.STONE_SUPPRESS = frozenset()
    try:
        return run_variant(route, variant, joker, deal, fresh_prefix=fresh_prefix)
    finally:
        pv.STONE_SUPPRESS = saved


def exercised(variant: str, joker: str, facts: dict, probe_facts: dict | None, n_targets: int) -> list[str]:
    """Why the pair does not exercise what the variant is for ([] when it does)."""
    why = []
    if "selecting_hand" not in facts["phase"].lower():
        why.append(f"phase {facts['phase']}")
    if facts["board"] != board(variant, joker):
        why.append(f"board {facts['board']}")
    want = (1, 0) if variant in HAND_VARIANTS else (0, n_targets)
    if (facts["stones_hand"], facts["stones_deck"]) != want:
        why.append(f"stones hand/deck {facts['stones_hand']}/{facts['stones_deck']}, want {want}")
    on = probe_facts if (joker in SET and probe_facts is not None) else facts
    if not on["scores_on"]:
        why.append("scores off")
    if variant in ("b", "b_many") and not on["discard_ran"]:
        why.append("discard trials did not run")
    return why


# ------------------------------------------------------------------------------------------------ workers
_ROUTES: dict = {}


def _route(kind: str):
    if kind not in _ROUTES:
        _ROUTES[kind] = _nat_route_class()("v2") if kind == "nat" else _py_route_class()("v2")
    return _ROUTES[kind]


def _n_targets(route, variant, joker, deal) -> int:
    """How many cards the variant turns to Stone on this board (a hand-size joker such as Juggler draws a card when
    added, so the draw pile is shorter than with no joker)."""
    import shop09_support as S
    S.run_prefix(route, S.Fixture("n", deal, fixture(variant, joker, deal, None).prefix))
    return len(_targets(route.snap(), variant))


def py_job(args) -> dict:
    joker, variants, deals, fresh_prefix = args
    route = _route("py")
    out = {}
    for v in variants:
        rec: dict = {"board_intended": board(v, joker), "deal": deals[v]}
        try:
            real = run_variant(route, v, joker, deals[v], fresh_prefix=fresh_prefix)
            prb = run_probe(route, v, joker, deals[v], fresh_prefix=fresh_prefix)
            nt = _n_targets(route, v, joker, deals[v])
        except Exception as e:  # noqa: BLE001  (recorded as a skip with the reason, never dropped)
            rec.update(status="skip", reason=f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-1500:])
            out[v] = rec
            continue
        why = exercised(v, joker, real["facts"], prb["facts"], nt)
        rec.update(status="ok", facts=real["facts"], probe_facts=prb["facts"], bases_compared=real["bases_compared"],
                   bases_skipped=real["bases_skipped"], real_identical=not real["keys"], real_keys=real["keys"],
                   real_diff=real["per_base"], probe_diff_keys=prb["keys"], probe_diff=prb["per_base"],
                   exercised=not why, not_exercised_because=why)
        out[v] = rec
    return {"joker": joker, "variants": out}


def nat_job(args) -> dict:
    joker, _variants, deals, fresh_prefix = args
    import shop09_support as S
    route = _route("nat")
    rec: dict = {"board_intended": board("a", joker), "deal": deals["a"]}
    try:
        real = run_variant(route, "a", joker, deals["a"], fresh_prefix=fresh_prefix)
        py_a = S.member(route.py, fixture("a", joker, deals["a"], None), "a")   # the companion, same member A
        pn = S.diff(py_a, real["a"])
        nt = 1
    except Exception as e:  # noqa: BLE001
        rec.update(status="skip", reason=f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-1500:])
        return {"joker": joker, "native": rec}
    why = exercised("a", joker, real["facts"], None, nt)
    if joker in SET and why == ["scores off"]:
        why = []                                   # the gate is on for the set members (expected); board and Stones hold
    rec.update(status="ok", facts=real["facts"], bases_compared=real["bases_compared"],
               bases_skipped=real["bases_skipped"], real_identical=not real["keys"], real_keys=real["keys"],
               real_diff=real["per_base"], board_ok=real["facts"]["board"] == board("a", joker),
               py_eq_nat_a=pn == {}, py_nat_diff_a=pn, exercised=not why, not_exercised_because=why)
    return {"joker": joker, "native": rec}


def _init():
    import os
    os.environ.setdefault("OMP_NUM_THREADS", "1")


# ------------------------------------------------------------------------------------------------ evaluation
def evaluate_py(results: dict) -> dict:
    sensitive: dict[str, dict[str, list[str]]] = {}
    real_bad: dict[str, dict] = {}
    b_bad: dict[str, dict] = {}
    skips: dict[str, dict] = {}
    not_ex: dict[str, dict] = {}
    n_ok = n_ex = 0
    for j, vs in results.items():
        for v, r in vs.items():
            if r["status"] != "ok":
                skips.setdefault(j, {})[v] = r["reason"]
                continue
            n_ok += 1
            if r["exercised"]:
                n_ex += 1
            else:
                not_ex.setdefault(j, {})[v] = r["not_exercised_because"]
            if not r["real_identical"]:
                real_bad.setdefault(j, {})[v] = r["real_keys"]
            if r["probe_diff_keys"]:
                sensitive.setdefault(j, {})[v] = r["probe_diff_keys"]
                if v in ("b", "b_many") and not set(r["probe_diff_keys"]) <= DISCARD_KEYS:
                    b_bad.setdefault(j, {})[v] = r["probe_diff_keys"]
    outside = sorted(set(sensitive) - SET)
    control = {j: sensitive[j] for j in sorted(SET & set(sensitive))}
    identical_jokers = sorted(j for j, vs in results.items()
                              if all(r["status"] == "ok" and r["real_identical"] for r in vs.values()))
    return {"jokers": len(results), "pairs_ok": n_ok, "pairs_exercised": n_ex, "not_exercised": not_ex,
            "jokers_identical_on_every_variant": len(identical_jokers), "real_not_identical": real_bad,
            "probe_sensitive": sensitive, "probe_sensitive_set": sorted(sensitive),
            "subset_of_vampire_midas": not outside, "probe_outside_set": outside,
            "variant_b_non_discard_keys": b_bad, "positive_control_fires": bool(control),
            "positive_control": control, "skips": skips,
            "pass": not real_bad and not outside and not b_bad and bool(control)}


def evaluate_nat(results: dict) -> dict:
    ok = {j: r for j, r in results.items() if r["status"] == "ok"}
    bad = {j: r["real_keys"] for j, r in ok.items() if not r["real_identical"]}
    par = {j: r["py_nat_diff_a"] for j, r in ok.items() if not r["py_eq_nat_a"]}
    brd = {j: r["facts"]["board"] for j, r in ok.items() if not r["board_ok"]}
    not_ex = {j: r["not_exercised_because"] for j, r in ok.items() if not r["exercised"]}
    skips = {j: r["reason"] for j, r in results.items() if r["status"] != "ok"}
    return {"jokers": len(results), "pairs_ok": len(ok), "pairs_exercised": len(ok) - len(not_ex),
            "not_exercised": not_ex, "real_not_identical": bad, "py_nat_differ": par, "board_wrong": brd,
            "skips": skips, "pass": not bad and not par and not brd}


def vampire_b_deal(route, *, fresh_prefix: bool = False) -> tuple[int, list]:
    """The first deal in DEALS that suits variant b and where the Vampire probe differs with one draw-pile Stone."""
    tried = []
    for deal in DEALS:
        try:
            import shop09_support as S
            obs = S.run_prefix(route, S.Fixture("p", deal, steps("b")))
            if not deal_ok(route, obs, "b"):
                continue
            keys = run_probe(route, "b", "j_vampire", deal, fresh_prefix=fresh_prefix)["keys"]
        except LookupError:
            continue
        tried.append([deal, keys])
        if keys:
            return deal, tried
    raise LookupError(f"no deal where the Vampire probe sees a single draw-pile Stone: {tried}")


def sweep(kind: str, jokers: list[str] | None, variants: list[str], workers: int, *, fresh_prefix: bool = False) -> dict:
    t0 = time.time()
    keys, src = wheel_jokers()
    vend = vendored_jokers()
    sel = jokers or keys
    unknown = sorted(set(sel) - set(keys))
    if unknown:
        raise SystemExit(f"unknown joker keys: {unknown}")
    route = _route(kind)
    py = route.py if kind == "nat" else route
    deals = {"a1": base_deal(py, "a1"), "a": base_deal(py, "a")}
    for v in ("c", "d", "b_many"):
        deals[v] = deals["a"]
    b_tried: list = []
    if kind == "py" and "b" in variants:
        deals["b"], b_tried = vampire_b_deal(py, fresh_prefix=fresh_prefix)
    if kind == "nat":
        variants = ["a"]
    jobs = [(j, variants, deals, fresh_prefix) for j in sel]
    fn = nat_job if kind == "nat" else py_job
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers, initializer=_init) as ex:
            rows = list(ex.map(fn, jobs, chunksize=1))
    else:
        rows = [fn(j) for j in jobs]
    import public_view as pv
    meta = {"route": kind, "python": sys.executable, "joker_source": src, "joker_count_wheel": len(keys),
            "joker_count_vendored": len(vend), "wheel_equals_vendored": (keys == vend) if vend else None,
            "jokers_swept": len(sel), "prefix": PREFIX, "deal_range": [DEALS.start, DEALS.stop - 1], "deals": deals,
            "b_deal_search": b_tried, "variants": variants, "bases": [list(b) for b in BASES], "high_need": HIGH_NEED,
            "workers": workers, "fresh_prefix": fresh_prefix, "seconds": round(time.time() - t0, 1), "v2_digest": pv.digest(),
            "stone_suppress": sorted(pv.STONE_SUPPRESS),
            "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    try:
        from importlib.metadata import version
        meta["jackdaw_dist"] = version("jackdaw")
        if kind == "nat":
            meta["balatro_native_dist"] = version("balatro_native")
    except Exception:  # noqa: BLE001
        pass
    if kind == "py":
        res = {r["joker"]: r["variants"] for r in rows}
        return {"meta": meta, "summary": evaluate_py(res), "results": res}
    res = {r["joker"]: r["native"] for r in rows}
    return {"meta": meta, "summary": evaluate_nat(res), "results": res}


def merge(py_path: str, nat_path: str | None) -> dict:
    py = json.loads(Path(py_path).read_text())
    out = {"python_route": py}
    if nat_path:
        out["native_route"] = json.loads(Path(nat_path).read_text())
    nat_s = out.get("native_route", {}).get("summary", {})
    out["verdict"] = {"python_pass": py["summary"]["pass"], "native_pass": nat_s.get("pass"),
                      "probe_sensitive_set": py["summary"]["probe_sensitive_set"],
                      "subset_of_vampire_midas": py["summary"]["subset_of_vampire_midas"],
                      "v2_digest_python": py["meta"]["v2_digest"],
                      "v2_digest_native_venv": out.get("native_route", {}).get("meta", {}).get("v2_digest")}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--route", choices=("py", "nat"))
    ap.add_argument("--jokers", nargs="*")
    ap.add_argument("--variants", nargs="*", default=list(VARIANTS))
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--fresh-prefix", action="store_true", help="Replay the full setup for every A and B member")
    ap.add_argument("--out", required=True)
    ap.add_argument("--merge", nargs="+", metavar="JSON")
    a = ap.parse_args()
    if a.merge:
        res = merge(a.merge[0], a.merge[1] if len(a.merge) > 1 else None)
        ok = res["verdict"]["python_pass"] and res["verdict"]["native_pass"] in (True, None)
        print(json.dumps(res["verdict"], indent=1))
    else:
        bad = sorted(set(a.variants) - set(VARIANTS))
        if bad or not a.route:
            ap.error(f"--route required; unknown variants {bad}")
        res = sweep(a.route, a.jokers, a.variants, a.workers, fresh_prefix=a.fresh_prefix)
        ok = res["summary"]["pass"]
        s = res["summary"]
        print(json.dumps({k: s[k] for k in s if k not in ("probe_sensitive",)}, indent=1)[:6000])
        print("meta", json.dumps(res["meta"]))
    Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True))
    print("PASS" if ok else "FAIL (FINDING: see the summary)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
