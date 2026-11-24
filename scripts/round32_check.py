"""Round 32 checker (round32_plan.md v4 section 5; build brief deliverable 4): (a) archive replay, (b) on/off, (c)
coverage. Every game is keyed (copy, deal).

**(a) Archive replay.** The reference is the world game in the checkpoint file `lists/sample.tsv` binds for the
copy-deal, read only after the file's bytes hash to the bound sha256 (phase0_data.md: every bound game equals its
`round30_check.world()` game on every stream). Both sides lose the Round 32 route records (`reset_hash`, the `round32`
block) and then go through Round 31's comparator (`round31_check.end_to_end_failures`: identity block, arm, `trace` and
the replay-only event steps removed; a played treatment game keeps its LHF summaries and `lhf_exec`; a control fill
needs them absent or zero and no F activity). Plus the identity pins, a complete trace, the AO stream, the terminal
record and a well-formed post-reset hash.

**(b) On/off.** Two lines of the same game, capture off then on: equal post-reset hash, equal trace (every resolved
action and post-step hash, RR78, R and AO helper steps included), and every other line field equal after removing only
`ONOFF_DROP` at the top level and the pinned timing keys (`shop25_check.TIMING_KEYS`) at any depth. The off line's
capture flag is False, the on line's True.

**(c) Coverage.** Per game and per field (`COVERAGE_FIELDS`); a failing field is blocked, never zero exposure, and
the game keeps its weight. No check raises: missing or malformed capture data is a failure of the field it blocks.
`decisions` (one row per decision point with its artifact record pair, key and hash; resolved and proposed descriptors
equal to their table entries and the trace; actions equal to their events; exit, RR78 and AO steps reconciled),
`offer_ids` (each shelf offer, resolved entity and target card resolves to its area, slot and sort_id in the row's
state), `shelves` (each shelf row equal to the shelf of its decision row's state; entry, every reroll, proposed and
post-scripted exit; the shelf transitions), `packs` (contents, dealt hand, kind, picks and return phase against the
state, at every row), `reconcile` (buys, redemptions, opens and picks one to one with their events; every shown offer
has a fate record whose points are the rows that show it and whose fate events each match an executed action and the
shelf), `hidden` (the scorer loader refuses a hidden part; the public part conforms to the frozen schema; blob hashes;
the partition: no allowlisted path in the hidden part, order permutations), `boundary` (every record reassembles to the
pre-action boundary hash), `firings` (each RR78 firing's key, evaluations, payloads and R pair counts against rr_log,
links to its decision rows, its complete helper range against the trace), `fixtures` (each anchor's fixture: one per
visit, lossless, initial hash at the archived firing step, helper sequence equal to the firing's and the trace's),
`masks` (engine mask facts, targeting facts and the base, wrapper and network masks against the table and the resolved
action), `values` (cash, slots, held counts, sale values and interest inputs against the reassembled state and the
cash-outs; the next blind against the archived blinds stream).

Usage (a dispatcher OUT: its accepted games only, re-verified; an invalid pass refuses; `--raw` reads an ad-hoc folder):
  python scripts/round32_check.py archive OUT [--cell CELL] [--json FILE]   # (a) every accepted game
  python scripts/round32_check.py coverage OUT [--cell CELL] [--json FILE]  # (c) every accepted capture-on game
  python scripts/round32_check.py onoff OUT [--json FILE]                   # (b) an identity OUT's accepted pairs
  python scripts/round32_check.py onoff OFF_OUT ON_OUT --raw                # (b) two ad-hoc folders
"""
from __future__ import annotations

import argparse
import collections
import functools
import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round29_check as r29  # noqa: E402
import round31_check as r31  # noqa: E402
import round32_capture as rc  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

ARCHIVE = Path("~/personal_projects/balatro_rl/archive/round29/out").expanduser()
BASE = "LHF2RR78AOa4"
ROUTE_RECORDS = ("reset_hash", "round32")
ONOFF_DROP = ("seconds", "round32", "file")
TIMING_KEYS = r29.c25.TIMING_KEYS
COVERAGE_FIELDS = ("decisions", "offer_ids", "shelves", "packs", "reconcile", "hidden", "boundary", "firings",
                   "fixtures", "masks", "values")
PREFIX_SCHEMA = "round32-prefix-v1"
canonical = r29.canonical
SHOP_PHASES = ("shop", "pack_opening")
NAMES = {"BuyCard": rc.BUY, "BuyAndUse": rc.BUY_AND_USE, "RedeemVoucher": rc.REDEEM, "OpenBooster": rc.OPEN,
         "PickPackCard": rc.PICK, "Reroll": rc.REROLL, "NextRound": rc.NEXT_ROUND, "SkipPack": rc.SKIP_PACK}


# ------------------------------------------------------------------------------------------------ the list and world
def sample() -> dict[tuple[int, int], dict]:
    return {(int(r["copy"]), int(r["deal"])): r for r in rss.round32_list("sample")}


@functools.lru_cache(maxsize=16)
def _archive_file(path: str, want_sha: str) -> dict[int, dict]:
    raw = Path(path).read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != want_sha:
        raise SystemExit(f"{path}: sha256 {got} is not the bound {want_sha}")
    out = {}
    for line in gzip.decompress(raw).decode().splitlines():
        if line.strip():
            g = json.loads(line)
            out[int(g["row"]["seed"])] = g
    return out


def reference(key: tuple[int, int], archive: Path = ARCHIVE) -> tuple[dict, bool]:
    """(the world game, is a control fill) of one sample copy-deal, from its bound checkpoint file."""
    row = sample()[key]
    games = _archive_file(str(Path(archive) / row["archive_file"]), row["archive_sha256"])
    if key[1] not in games:
        raise SystemExit(f"{row['archive_file']}: deal {key[1]} not in the bound file")
    return games[key[1]], row["source"] == "control_fill"


def read_games(out: Path) -> dict[tuple[int, int], dict]:
    return r31.read_games(Path(out) / "ckpt") if (Path(out) / "ckpt").is_dir() else r31.read_games(Path(out))


def strip32(g: dict) -> dict:
    return {k: v for k, v in g.items() if k not in ROUTE_RECORDS}


# ------------------------------------------------------------------------------------------------ (a) archive replay
def identity_failures(lab: str, k: int, g: dict) -> list[str]:
    got = g.get("identity") or {}
    bad = []
    want = r29.want_identity(k, BASE)
    if canonical(r29.gameplay(got)) != canonical(want):
        bad.append(f"{lab}: identity differs from the {BASE} pins in {r29.sc.differing_keys(r29.gameplay(got), want)}")
    if got.get("model_sha256") != r29.PINS[k]:
        bad.append(f"{lab}: model sha256 is not copy {k}'s pin")
    if r29.c22.engine_platform(got.get("engine")) is None:
        bad.append(f"{lab}: engine {got.get('engine')} is not a frozen platform wheel")
    return bad


def reset_hash_failures(lab: str, g: dict) -> list[str]:
    h = g.get("reset_hash")
    ok = isinstance(h, str) and len(h) == 64 and all(c in "0123456789abcdef" for c in h)
    return [] if ok else [f"{lab}: no post-reset hash"]


def archive_failures(key: tuple[int, int], rep: dict, ref: dict | None = None, fill: bool | None = None,
                     check_identity: bool = True) -> list[str]:
    """Plan 5(a): one replay against its world record."""
    lab = f"copy {key[0]} deal {key[1]}"
    if ref is None:
        ref, fill = reference(key)
    bad = identity_failures(lab, key[0], rep) if check_identity else []
    bad += reset_hash_failures(lab, rep) + r31.trace_failures(lab, rep) + r31.ao_failures(lab, rep)
    bad += r31.end_to_end_failures(lab, strip32(ref), strip32(rep), bool(fill))
    bad += r31.termination_failures(lab, rep)
    return bad


# ------------------------------------------------------------------------------------------------ (b) on/off
def onoff_failures(lab: str, off: dict, on: dict) -> list[str]:
    """Plan 5(b): the capture-off and capture-on lines of one game."""
    bad = []
    if (off.get("round32") or {}).get("capture") is not False or (on.get("round32") or {}).get("capture") is not True:
        bad.append(f"{lab}: capture flags are not off then on")
    if not isinstance(off.get("reset_hash"), str) or off.get("reset_hash") != on.get("reset_hash"):
        bad.append(f"{lab}: post-reset hashes differ")
    if not isinstance(off.get("trace"), list) or canonical(off.get("trace")) != canonical(on.get("trace")):
        bad.append(f"{lab}: traces (resolved actions, post-step hashes) differ")
    a, b = ({k: v for k, v in g.items() if k not in ONOFF_DROP} for g in (off, on))
    if set(a) != set(b):
        bad.append(f"{lab}: line fields differ: {sorted(set(a) ^ set(b))}")
    for k in sorted(set(a) & set(b)):
        if canonical(r29.c25.strip_timing(a[k])) != canonical(r29.c25.strip_timing(b[k])):
            bad.append(f"{lab}: field {k} differs")
    return bad


# ------------------------------------------------------------------------------------------------ (c) coverage
class CaptureUnreadable(Exception):
    """A capture part that is missing, malformed or not the bytes its line binds (a coverage failure, never a crash)."""


def load_capture(g: dict, capture_dir: Path) -> dict | None:
    """The game's capture parts, each verified against the sha256 its line binds; None when the line binds none.
    Raises CaptureUnreadable for a missing, altered or malformed part, with a stable code that names the part and its
    file relative to the capture folder, never the folder (code review r3 item 4: staging and publication give the same
    evidence)."""
    parts = (g.get("round32") or {}).get("parts") or {}
    if not parts:
        return None
    out = {}
    for part, meta in parts.items():
        rel = meta.get("file") if isinstance(meta, dict) else None
        if not isinstance(rel, str) or not rel or Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise CaptureUnreadable(f"capture part {part}: unreadable (no relative file)")
        f = Path(capture_dir) / rel
        try:
            raw = f.read_bytes()
        except FileNotFoundError:
            raise CaptureUnreadable(f"capture part {part} ({rel}): unreadable (missing)") from None
        except OSError as e:
            raise CaptureUnreadable(f"capture part {part} ({rel}): unreadable ({type(e).__name__})") from None
        if hashlib.sha256(raw).hexdigest() != meta.get("sha256"):
            raise CaptureUnreadable(f"capture part {part} ({rel}): unreadable (not the bytes the line binds)")
        try:
            out[part] = json.loads(gzip.decompress(raw))
        except (OSError, ValueError, EOFError) as e:
            raise CaptureUnreadable(f"capture part {part} ({rel}): unreadable (not gzip JSON: {type(e).__name__})") \
                from None
        out[part + "_path"] = f
    for part in ("records", "public", "hidden"):
        if not isinstance(out.get(part), dict):
            raise CaptureUnreadable(f"capture part {part}: unreadable (not declared)")
    return out


def boundary_of(g: dict, step: int, post: dict[int, str] | None = None) -> str | None:
    if step == 0:
        return g.get("reset_hash")
    return (post if post is not None else {int(s): h for s, a, h in g["trace"]}).get(step - 1)


class _Game:
    """One game's coverage inputs with the maps every field reads, built once per game (should-fix 2)."""

    def __init__(self, key, g: dict, cap: dict, anchors: dict) -> None:
        self.key, self.g, self.cap, self.anchors = key, g, cap, anchors
        self.lab = f"copy {key[0]} deal {key[1]}"
        self.rec, self.pub, self.hid = cap["records"], cap["public"], cap["hidden"]
        self.rows = self.rec["decisions"]
        trace = g.get("trace") if isinstance(g.get("trace"), list) else []
        self.post = {int(s): h for s, a, h in trace}
        self.tidx = {int(s): (None if a is None else int(a)) for s, a, h in trace}
        self.events = [e for e in g.get("events", []) if e.get("phase") in SHOP_PHASES]
        self._states: dict[int, dict | None] = {}

    def state(self, r: dict) -> dict | None:
        """The row's expanded public record, or None when its reference does not resolve."""
        i = r.get("public_ref")
        if i not in self._states:
            try:
                st = rc.record_state(self.pub, None, i)[0] if isinstance(i, int) and 0 <= i < len(
                    self.pub["records"]) else None
            except (KeyError, IndexError, TypeError):
                st = None
            self._states[i] = st
        return self._states[i]

    def hidden(self, r: dict) -> dict | None:
        try:
            return rc.record_state(self.pub, self.hid, r["public_ref"])[1]
        except (KeyError, IndexError, TypeError, AssertionError):
            return None


def coverage_failures(key: tuple[int, int], g: dict, cap: dict | None,
                      anchors: dict[int, dict] | None = None) -> dict[str, list[str]]:
    """Plan 5(c) per field (code review r2 B3). Every capture record family is rebuilt independently from the
    archive-checked line (trace, shop and pack events, blinds, the interest series, rr_log, ao_log) and the
    boundary-verified states (each artifact record whose reassembled engine hash is its pre-action boundary hash, and
    the engine replayed through the trace from such a state where no row was captured), then compared whole with the
    captured records: duplicates, omissions and any changed or unknown key fail. Each record key has a named owning
    field (`ROW_OWNERS`, `FAMILY_OWNERS`). `anchors`: this game's rr78_replay20 rows by visit (default: from the
    pinned list; a pinned-list refusal propagates as SystemExit, never a field failure). Never raises otherwise: missing
    or malformed capture data fails the fields it blocks, and the game keeps its weight."""
    lab = f"copy {key[0]} deal {key[1]}"
    out: dict[str, list[str]] = {f: [] for f in COVERAGE_FIELDS}
    if cap is None:
        for f in COVERAGE_FIELDS:
            out[f].append(f"{lab}: no capture parts")
        return out
    if anchors is None:
        anchors = rc.anchors_for(*key)                   # a pin refusal is run level (fix A point 15)
    try:
        G = _Game(key, g, cap, anchors)
        if not isinstance(G.rows, list):
            raise TypeError("the records part has no decision rows")
    except Exception as e:  # noqa: BLE001 (a capture the checker cannot read blocks every field)
        for f in COVERAGE_FIELDS:
            out[f].append(f"{lab}: capture unreadable ({type(e).__name__}: {e})"[:500])
        return out
    for f, check in (("hidden", _hidden), ("boundary", _boundary)):
        try:
            check(G, out[f])
        except Exception as e:  # noqa: BLE001
            out[f].append(f"{lab}: {f}: malformed or missing capture data ({type(e).__name__}: {e})"[:500])
    try:
        exp = _rebuild(G)
    except Exception as e:  # noqa: BLE001 (archive evidence the rebuild cannot read blocks every rebuilt field)
        for f in REBUILT_FIELDS:
            out[f].append(f"{lab}: the expected records cannot be rebuilt ({type(e).__name__}: {e})"[:500])
        return out
    try:
        _compare(G, exp, out)
    except Exception as e:  # noqa: BLE001
        for f in REBUILT_FIELDS:
            out[f].append(f"{lab}: the records cannot be compared ({type(e).__name__}: {e})"[:500])
    for f in out:                                         # one message per distinct failure, at most 20 per field
        seen: dict[str, None] = {}
        for x in out[f]:
            seen.setdefault(x[:500], None)
        out[f] = list(seen)[:20]
    return out


def _bits(x, n: int | None = None) -> bool:
    return isinstance(x, str) and set(x) <= {"0", "1"} and (n is None or len(x) == n)


def _int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


# The owning field of every decision-row key (code review r2 B3): a row is compared whole, and a difference in a key
# fails each field named for it. A key not named here (an unknown key) fails `decisions`.
ROW_OWNERS: dict[str, tuple[str, ...]] = {
    **{k: ("decisions",) for k in ("copy", "deal", "row", "kind", "phase", "visit", "step", "order", "public_ref",
                                   "public_sha256")},
    "proposal": ("decisions", "offer_ids"), "resolved": ("decisions", "offer_ids"),
    "shelf": ("shelves", "offer_ids"), "pack": ("packs", "offer_ids"),
    **{k: ("masks",) for k in ("targeting", "table", "base_mask", "wrapper_mask", "net_mask", "masks")},
    **{k: ("firings",) for k in ("scripted_exclusions", "rr_firing", "rr_k", "rr_next")},
    **{k: ("values",) for k in ("ante", "blind_on_deck", "blinds_beaten", "dollars", "interest_cap", "interest_amount",
                                "interest_now", "interest_next_cashout", "reroll_cost", "free_rerolls", "joker_slots",
                                "jokers_held", "consumable_slots", "consumables_held", "joker_sale_values",
                                "consumable_sale_values", "board", "consumables", "next_blind", "next_cell")},
    "public_schema_failures": ("hidden",),
}
# The owning field of every other record family, compared whole.
FAMILY_OWNERS = {"shelves": ("shelves",), "executed": ("reconcile",), "offers": ("reconcile",),
                 "cashouts": ("values",), "rr_firings": ("firings",), "r_pairs": ("firings",),
                 "ao_firings": ("decisions",)}
RECORDS_KEYS = ("schema", "copy", "deal", "decisions", *FAMILY_OWNERS)
REBUILT_FIELDS = tuple(f for f in COVERAGE_FIELDS if f not in ("hidden", "boundary"))
# The frozen payload of an R evaluation (the scalar fields of `q_fired.evals[k].row`), each equal to its rr_log row.
EVAL_PAYLOAD_KEYS = ("a", "ante", "best_passes", "blinds_done", "buy_action", "buy_hash", "buy_key", "buy_sid",
                     "buy_slot", "cost", "current_attempt", "current_fail", "degenerate", "dollars", "events_before",
                     "hash_before", "inel_class", "inel_neg_capacity", "inel_reserve", "inel_stone",
                     "inel_unaffordable", "lb", "mean_new", "mean_old", "n_jokers", "n_offers", "outcome",
                     "pairs_legal", "passing", "preflight_attempts", "preflight_fail", "preflight_ok", "r",
                     "sale_action", "sale_hash", "scorer_fail", "seed", "sell_index", "sell_key", "sell_sid",
                     "sell_value", "slots", "step", "visit", "wins")
R_PAIR_KEYS = ("firing", "k", *rc.R_PAIR_FIELDS)
RR_LABELS = ("RR", "RAO")                               # rao.RR_LABEL (rerolls), rao.RULE_LABEL (trades)
IDLE_TYPES = frozenset({15, 16, 17, 18, 19, 20})        # balatro_wrappers.IDLE_ACTION_TYPES
CARD_SELECT = frozenset({0, 1})                         # balatro_wrappers.CARD_SELECT_TYPES
_ENV: list = []


def _table_env():
    """One CompatGymEnv for offline tables (`compat_env.table_for_game`), made as the play loop's base env is."""
    if not _ENV:
        import compat_env as ce
        from balatro_wrappers import make_base_env
        e = make_base_env()
        while not isinstance(e, ce.CompatGymEnv):
            e = e.env
        _ENV.append(e)
    return _ENV[0]


def wrapper_bits(table: list, forced) -> str:
    """RunWrapper.action_masks over a table rebuilt offline: the idle types masked (the engine mask back if that left
    nothing), and with a forced card only the play and discard combos that hold it."""
    m = [t not in IDLE_TYPES for t, e, c in table]
    if not any(m):
        m = [True] * len(table)
    if forced is not None:
        m = [ok and not (t in CARD_SELECT and forced not in tuple(c or ())) for ok, (t, e, c) in zip(m, table)]
    return rc.bits(m)


class _Expected:
    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.shelves: list[dict] = []
        self.executed: list[dict | None] = []
        self.cashouts: list[dict] | None = []
        self.offers: list[dict] = []
        self.firings: list[dict] = []
        self.ao: list[dict] = []
        self.pairs: dict[tuple[str, int], dict] = {}     # (firing, k) -> {"n", "passing", "state"}
        self.fixtures: dict[int, dict] = {}
        self.problems: dict[str, list[str]] = collections.defaultdict(list)


def _rebuild(G: _Game) -> _Expected:
    """The records the capture must have written for this game, from independent evidence only (see
    `coverage_failures`). A step whose state cannot be established leaves None where its records would be, so the
    captured records there fail."""
    from jackdaw.core.game import Game, _from_json
    from jackdaw.env.rust_env import factored_to_engine_action as to_engine
    import numpy as np
    import compat_env as ce
    g, (copy_, deal), X = G.g, G.key, _Expected()
    post, tidx = G.post, G.tidx
    ev: dict[int, dict] = {}
    for e in G.events:
        s = e.get("step")
        if not _int(s) or s in ev:
            raise ValueError(f"a shop or pack event without its step, or two at step {s}")
        ev[s] = e
    ao_log = list(g.get("ao_log") or [])
    ao_steps = {int(a["step"]) + i: a for a in ao_log for i in range(int(a.get("swaps") or 0))}
    blinds = sorted((b for b in g.get("blinds") or [] if _int(b.get("blind_no"))), key=lambda b: b["blind_no"])
    beaten = [b for b in blinds if b.get("outcome") == "beaten" and _int(b.get("end_step"))]
    interest = [int(x) for x in str((g.get("row") or {}).get("interest") or "").split()]
    if len(interest) > len(beaten):
        X.problems["values"].append(f"{len(interest)} archived interest values for {len(beaten)} beaten blinds")
        X.cashouts = None
    else:                                                 # every CashOut ends a beaten blind (archived end_step)
        X.cashouts = [{"step": int(b["end_step"]), "interest": interest[i]} for i, b in enumerate(beaten[:len(interest)])]

    def beaten_before(s: int) -> int:
        return sum(1 for b in beaten if b["end_step"] < s)

    states: dict[int, dict] = {}                          # pre-action step -> boundary-verified state (JSON form)
    for i, prec in enumerate(G.pub["records"]):
        try:
            s = int(prec["key"][2])
            if s in states:
                continue
            p, h = rc.record_state(G.pub, G.hid, i)
            full = rc.reassemble(p, h)
            if Game.from_dict(_from_json(full)).state_hash() == boundary_of(g, s, post):
                states[s] = full
        except Exception:  # noqa: BLE001 (a record that does not reassemble verifies nothing)
            continue
    # shop visits entered before a step: one after every beaten blind's CashOut, plus the first shop when the run
    # starts in one (a fixture state; a panel game starts at a blind)
    start_shop = int((states.get(0) or {}).get("phase") == "shop")
    env, rng = _table_env(), np.random.default_rng(0)
    desc: dict[int, dict] = {}
    at: dict[int, tuple] = {}                             # step -> (state, table rows, GameActionMask, target info)
    game, nxt = None, None
    for t in sorted(set(ev) | set(ao_steps)):             # every engine action at a shop or pack state
        if t in states:
            d = states[t]
            game = Game.from_dict(_from_json(d))
        elif game is not None and nxt == t:
            d = rc.jsonable(game.to_dict())
        else:
            game = None
            continue
        table, gm = ce.table_for_game(env, game, rng)
        i = tidx.get(t)
        at[t] = (d, rc.table_rows(table), gm, rc.target_info(game, d))
        if i is None or not 0 <= i < len(table):
            game = None
            continue
        rule = "AO" if t in ao_steps else str(ev[t].get("rule", ""))
        x = rc.describe(table[i], i, d, rule)
        if rule == "AO":
            x["entity_key"] = ""                          # the capture's AO record names the moving joker by id only
        desc[t] = x
        game.step(to_engine(table[i], game))
        nxt = t + 1
        if game.state_hash() != post.get(t):
            game = None
    X.executed = [None if t not in desc else {"step": t, **desc[t]} for t in sorted(set(ev) | set(ao_steps))]

    # decision points (plan section 2): kind a at every network decision (an exit's at the first scripted step before
    # its NextRound), kind b after every RR78 reroll, kind c at every network NextRound
    scripted = {t for t, e in ev.items() if e.get("rule") != ""} | set(ao_steps)
    pts: list[tuple[int, str, dict]] = []
    for t in sorted(ev):
        e = ev[t]
        if e.get("rule") != "":
            if e.get("rule") == "RR" and e.get("action") == "Reroll":
                pts.append((t + 1, "b", {}))
            continue
        if e.get("action") == "NextRound":
            p = t
            while p - 1 in scripted:
                p -= 1
            pts += [(p, "a", {"exit": t}), (t, "c", {})]
        else:
            pts.append((t, "a", {}))
    pts.sort(key=lambda x: (x[0], "abc".index(x[1])))
    rec_index = {}
    for i, prec in enumerate(G.pub["records"]):
        k = prec.get("key") if isinstance(prec, dict) else None
        if isinstance(k, list) and len(k) == 5:
            rec_index.setdefault(tuple(k[2:]), i)

    # RR78 firings (rr_log) and the rows they link
    evals = collections.defaultdict(list)
    for r in g.get("rr_log") or []:
        if r.get("kind") == "eval":
            evals[(int(r["visit"]), int(r["step"]))].append(r)
    links: dict[tuple[int, str], dict] = {}
    for (visit, f0), lg in sorted(evals.items(), key=lambda x: x[0][1]):
        lg.sort(key=lambda r: int(r["k"]))
        l0 = lg[0]
        hsteps, t = [], f0
        while ev.get(t, {}).get("rule") in RR_LABELS:
            hsteps.append(t)
            t += 1
        rerolls, swap_k, stop = int(l0["firing_rerolls"]), l0["firing_swap_k"], l0["firing_stop"]
        key = f"{copy_}:{deal}:{visit}:{f0}"
        reroll_steps = [t for t in hsteps if ev[t].get("action") == "Reroll"]
        nexts = ["reroll" if k < rerolls else ("trade" if swap_k == k else f"stop:{stop}") for k in range(len(lg))]
        f = {"key": key, "copy": copy_, "deal": deal, "visit": visit, "step": f0, "stop": stop,
             "evaluations": int(l0["firing_evaluations"]), "rerolls": rerolls, "swap_k": swap_k,
             "spend": l0["firing_spend"], "steps": len(hsteps), "evals": [],
             "helpers": [None if t not in desc else {"step": t, **desc[t], "hash_after": post.get(t),
                                                      "trace_index": tidx.get(t)} for t in hsteps]}
        point_of = {0: (f0, "a")} | {j + 1: (s + 1, "b") for j, s in enumerate(reroll_steps)}
        for k, r in enumerate(lg):
            payload = {c: r.get(c) for c in EVAL_PAYLOAD_KEYS}
            f["evals"].append({"k": k, "rerolls_before": k, "outcome": r.get("outcome"), "next": nexts[k],
                               "decision_row": point_of.get(k), "pairs": int(r.get("preflight_attempts") or 0),
                               "eval": payload})
            X.pairs[(key, k)] = {"n": int(r.get("preflight_attempts") or 0), "passing": int(r.get("passing") or 0),
                                 "point": point_of.get(k), "eval": payload}
        links[(f0, "a")] = {"rr_firing": key, "se": (0, f["evals"][0])}
        for j, s in enumerate(reroll_steps):
            k = j + 1
            links[(s + 1, "b")] = {"rr_firing": key, "rr_k": k, "rr_next": nexts[k] if k < len(lg) else None,
                                   "se": (k, f["evals"][k]) if k < len(lg) else None,
                                   "last": s + 1 == f0 + len(hsteps)}
        X.firings.append(f)
        if visit in G.anchors:
            X.fixtures[visit] = {"schema": rc.FIXTURE_SCHEMA, "copy": copy_, "deal": deal, "visit": visit,
                                 "step": f0, "anchor": G.anchors[visit], "pre_hash": boundary_of(g, f0, post),
                                 "snapshot": states.get(f0), "firing": key, "stop": stop, "rerolls": rerolls,
                                 "helper_trace": f["helpers"]}

    # the rows
    order: dict[int, int] = collections.Counter()
    exit_rows: list[int] = []
    for s, kind, info in pts:
        o = order[s]
        order[s] += 1
        i = len(X.rows)
        if s not in at:
            X.rows.append({"kind": kind, "step": s, "order": o, "row": i, "_unverified": True})
            continue
        d, table, gm, tinfo = at[s]
        gs, cr, areas = d.get("game") or {}, d.get("current_round") or {}, d.get("areas") or {}
        pack, phase = d.get("pack"), d.get("phase")
        dollars, cap, amount = int(gs.get("dollars", 0)), int(gs.get("interest_cap", 0)), int(gs.get("interest_amount", 1))
        no_int = bool((d.get("modifiers") or {}).get("no_interest"))
        n = len(table)
        link = links.get((s, kind), {})
        w = wrapper_bits(table, gm.forced_card)
        w_ok = kind in ("a", "c") or (kind == "b" and link.get("last"))
        nb = next((b for b in blinds if _int(b.get("entry_step")) and b["entry_step"] > s), None)
        cash = None if X.cashouts is None else next((c for c in X.cashouts if c["step"] > s), None)
        if "exit" in info and info["exit"] != s:          # the exit proposal RR78 or AO answered first
            nr = [j for j, (t_, e_, c_) in enumerate(table) if t_ == rc.NEXT_ROUND]
            proposal = rc.describe(_fa(table[nr[0]]), nr[0], d, "") if len(nr) == 1 else None
        elif kind == "a":
            proposal = None if s not in desc else {**desc[s], "rule": ""}
        else:
            proposal = None
        ref = rec_index.get((s, o, kind))
        row = {"copy": copy_, "deal": deal, "row": i, "kind": kind, "phase": phase,
               "visit": start_shop + beaten_before(s) if (phase == "shop" or (pack or {}).get("return_phase") == "shop")
               else None,
               "step": s, "order": o, "ante": int((d.get("round_resets") or {}).get("ante", 0) or 0),
               "blind_on_deck": gs.get("blind_on_deck"), "blinds_beaten": beaten_before(s),
               "dollars": dollars, "interest_cap": cap, "interest_amount": amount,
               "interest_now": 0 if (dollars < 5 or no_int) else amount * min(dollars // 5, cap // 5),
               "interest_next_cashout": "unavailable" if cash is None else cash["interest"],
               "reroll_cost": cr.get("reroll_cost"), "free_rerolls": cr.get("free_rerolls"),
               "joker_slots": int(gs.get("joker_slots", 0)), "jokers_held": len(areas.get("jokers") or []),
               "consumable_slots": int(gs.get("consumable_slots", 0)),
               "consumables_held": len(areas.get("consumables") or []),
               "joker_sale_values": [(c.get("costs") or {}).get("sell_cost") for c in areas.get("jokers") or []],
               "consumable_sale_values": [(c.get("costs") or {}).get("sell_cost") for c in areas.get("consumables") or []],
               "board": [rc.card_brief(c) for c in areas.get("jokers") or []],
               "consumables": [rc.card_brief(c) for c in areas.get("consumables") or []],
               "shelf": rc.shelf_of(d),
               "pack": None if pack is None else {
                   "kind": pack.get("kind"), "choices_remaining": pack.get("choices_remaining"),
                   "return_phase": pack.get("return_phase"), "dealt": pack.get("dealt"),
                   "contents": [rc.card_brief(c) for c in areas.get("pack_cards") or []],
                   "dealt_hand": [rc.card_brief(c) for c in areas.get("hand") or []]},
               "proposal": proposal, "resolved": desc.get(s),
               "targeting": {**rc.mask_facts(gm), **tinfo}, "table": table, "base_mask": "1" * n,
               "wrapper_mask": w if w_ok else None, "net_mask": w if kind == "a" else None,
               "masks": {"base": "1" * n, "base_prefix": True, "base_read": True, "wrapper": w if w_ok else None,
                         "network": w if kind == "a" else "not_applicable"},
               "scripted_exclusions": None,
               "next_blind": None if nb is None else nb["blind_no"],
               "next_cell": None if nb is None else f"A{nb.get('ante')}_{nb.get('slot')}",
               "public_ref": ref,
               "public_sha256": None if ref is None else rc.public_sha(G.pub["records"][ref]["parts"])}
        if (row["next_blind"], row["next_cell"]) != rc.next_blind_of(d) or nb is None:
            X.problems["values"].append(f"row {i}: the state's next blind {rc.next_blind_of(d)} does not join the "
                                        f"archived progression")
        if "rr_firing" in link:
            row["rr_firing"] = link["rr_firing"]
        if kind == "b":
            row["rr_k"] = link.get("rr_k")
            if "rr_firing" in link:
                row["rr_next"] = link.get("rr_next")
        if link.get("se") is not None:
            k, e = link["se"]
            row["scripted_exclusions"] = {
                "rule": "RR78", "firing": link["rr_firing"], "k": k, "outcome": e["outcome"], "next": e["next"],
                "inel": {c[len("inel_"):]: e["eval"].get(c) for c in sorted(e["eval"]) if c.startswith("inel_")}}
        if "exit" in info:
            exit_rows.append(i)
        X.rows.append(row)
    rowno = {(r["step"], r["kind"]): r["row"] for r in X.rows}
    for f in X.firings:
        for e in f["evals"]:
            e["decision_row"] = None if e["decision_row"] is None else rowno.get(e["decision_row"])
    for (key_, k), p in X.pairs.items():
        r = X.rows[rowno[p["point"]]] if p["point"] in rowno else None
        p["state"] = None if r is None or r.get("_unverified") else at[r["step"]][0]

    # shelves (entry, after every reroll, proposed and post-scripted exits), in row order
    last_visit = None
    for r in X.rows:
        if r.get("_unverified"):
            X.shelves.append(None)
            continue
        reasons = []
        if r["kind"] == "a" and r["phase"] == "shop":
            prev = ev.get(r["step"] - 1, {})
            if r["visit"] != last_visit:
                reasons.append("entry")
                last_visit = r["visit"]
            elif prev.get("rule") == "" and prev.get("action") == "Reroll" and prev.get("phase") == "shop":
                reasons.append("after_network_reroll")
            if (r["proposal"] or {}).get("type") == rc.NEXT_ROUND:
                reasons.append("proposed_exit")
        elif r["kind"] == "b":
            reasons.append("after_rr78_reroll")
        elif r["kind"] == "c":
            reasons.append("post_scripted_exit")
        X.shelves += [{"row": r["row"], "step": r["step"], "order": r["order"], "kind": r["kind"],
                       "visit": r["visit"], "reason": why, "dollars": r["dollars"], "offers": r["shelf"]}
                      for why in reasons]

    class _Shim:
        rows = [r for r in X.rows if not r.get("_unverified")]
        executed_rows = [x for x in X.executed if x is not None]
    X.offers = rc.offer_fates(_Shim)
    X.ao = [{"step": int(a["step"]), "visit": int(a["visit"]), "reason": a.get("reason"), "swaps": int(a["swaps"]),
             "changed": bool(a.get("changed"))} for a in ao_log]
    return X


def _fa(entry: list):
    """A FactoredAction from a table row [type, entity, cards] (for `describe`)."""
    from jackdaw.env.game_spec import FactoredAction
    t, e, c = entry
    return FactoredAction(action_type=t, entity_target=e, card_target=None if c is None else tuple(c))


def _diff(a, b) -> str:
    """Where two JSON values first differ (a short path), for a failure message."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                return f".{k} {'missing' if k not in a else 'unexpected'}"
            if canonical(a[k]) != canonical(b[k]):
                return f".{k}{_diff(a[k], b[k])}"
        return ""
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return f" ({len(a)} items, {len(b)} expected)"
        for i, (x, y) in enumerate(zip(a, b)):
            if canonical(x) != canonical(y):
                return f"[{i}]{_diff(x, y)}"
        return ""
    return f" ({str(a)[:60]} != expected {str(b)[:60]})"


def _compare(G: _Game, X: _Expected, out: dict[str, list[str]]) -> None:
    """Every captured record family against its rebuild, whole (code review r2 B3)."""
    lab, rec = G.lab, G.rec

    def fail(fields, msg):
        for f in fields:
            out[f].append(f"{lab}: {msg}"[:500])
    for f, msgs in X.problems.items():
        for m in msgs:
            fail((f,), m)
    if not isinstance(rec, dict) or set(rec) != set(RECORDS_KEYS) or rec.get("schema") != rc.RECORDS_SCHEMA or \
            [rec.get("copy"), rec.get("deal")] != list(G.key):
        fail(("decisions",), f"the records part's keys, schema or game are not {list(RECORDS_KEYS)} of this game")
    got = [r for r in G.rows if isinstance(r, dict)]
    if len(got) != len(G.rows):
        fail(("decisions",), "a decision row is not an object")
    want = {(r["step"], r["order"], r["kind"]): r for r in X.rows}
    seen = set()
    for r in got:
        k = (r.get("step"), r.get("order"), r.get("kind"))
        if k in seen:
            fail(("decisions",), f"two decision rows at step {k[0]} order {k[1]} kind {k[2]}")
        seen.add(k)
        w = want.get(k)
        if w is None:
            fail(("decisions",), f"decision row {r.get('row')} at step {k[0]} kind {k[2]} is not a decision point")
            continue
        if w.get("_unverified"):
            fail(REBUILT_FIELDS, f"decision row {r.get('row')} at step {k[0]}: no boundary-verified state")
            continue
        for key in sorted(set(r) ^ set(w), key=str):     # key presence before values (code review r3 item 3)
            fail(ROW_OWNERS.get(key, ("decisions",)), f"row {r.get('row')} (step {k[0]} kind {k[2]}) key {key!r} is "
                                                      f"{'undeclared' if key in r else 'missing'}")
        for key in sorted(set(r) & set(w), key=str):
            if canonical(r[key]) != canonical(w[key]):
                fail(ROW_OWNERS.get(key, ("decisions",)), f"row {r.get('row')} (step {k[0]} kind {k[2]}) {key}"
                                                          f"{_diff(r.get(key), w.get(key))}")
    for k in sorted(set(want) - seen):
        fail(("decisions",), f"no decision row at step {k[0]} kind {k[2]} (a missing decision point)")
    # one to one (code review r3 item 3): the ordered decision keys are exactly each artifact part's record keys, so
    # no artifact record stands without a decision (and its boundary check), and none is duplicated or reordered
    keys = [[*G.key, r["step"], r["order"], r["kind"]] for r in X.rows]
    for part, doc, field in (("public", G.pub, "decisions"), ("hidden", G.hid, "hidden")):
        recs = doc.get("records") if isinstance(doc, dict) else None
        got_keys = [x.get("key") if isinstance(x, dict) else None for x in recs] if isinstance(recs, list) else None
        if got_keys != keys:
            extra = [] if got_keys is None else [x for x in got_keys if x not in keys]
            fail((field,), f"the {part} artifact records are not the decision points one to one, in order "
                           f"({0 if got_keys is None else len(got_keys)} records for {len(keys)} decisions"
                           f"{f'; first unpaired {extra[0]}' if extra else ''})")
    fams = {"shelves": X.shelves, "executed": X.executed, "offers": X.offers, "cashouts": X.cashouts,
            "rr_firings": X.firings, "ao_firings": X.ao}
    for fam, w in fams.items():
        g = rec.get(fam) if isinstance(rec, dict) else None
        if w is None or canonical(g) != canonical(w):
            fail(FAMILY_OWNERS[fam], f"{fam} differ from their rebuild{_diff(g, w) if w is not None else ''}")
    _compare_pairs(G, X, fail)
    _compare_fixtures(G, X, fail)


def _compare_pairs(G: _Game, X: _Expected, fail) -> None:
    """R's pair rows: exactly `R_PAIR_KEYS`; per evaluation, the rr_log's pre-flighted count in order, each (sale,
    buy) pair once, `passes` totalling its passing count; and each pair's sale and buy resolved against the evaluation
    row's verified state (the board joker at `i`: sort_id, key, sale value; the shelf joker at `slot`: sort_id, key,
    cost); every scored pair's statistics finite and its status consistent with `passes`; and R's best pair equal to
    the rr_log row's (identity and every reported scalar, `rc.best_pair_failures`, code review r3 item 11). The other
    pairs' simulated statistics have no archived evidence (fix report C point 2)."""
    pairs = G.rec.get("r_pairs")
    if not isinstance(pairs, list):
        fail(("firings",), "r_pairs is not a list")
        return
    groups: dict = collections.defaultdict(list)
    order = []
    for p in pairs:
        if not isinstance(p, dict) or set(p) != set(R_PAIR_KEYS):
            fail(("firings",), f"an R pair row's keys are not {list(R_PAIR_KEYS)}")
            return
        k = (p["firing"], p["k"])
        if k not in groups:
            order.append(k)
        groups[k].append(p)
    want_order = [k for k, v in X.pairs.items() if v["n"]]
    if order != want_order:
        fail(("firings",), "R pair rows name evaluations out of order or that pre-flighted no pair")
    for k, spec in X.pairs.items():
        got = groups.get(k, [])
        if len(got) != spec["n"] or len({(p["i"], p["slot"]) for p in got}) != len(got) or \
                sum(1 for p in got if p.get("passes") is True) != spec["passing"]:
            fail(("firings",), f"firing {k[0]} evaluation {k[1]}: {len(got)} R pair rows for {spec['n']} pre-flighted "
                               f"({spec['passing']} passing)")
            continue
        for x in rc.best_pair_failures(spec["eval"], got)[1][:3]:   # R's best pair against rr_log (r3 item 11)
            fail(("firings",), f"firing {k[0]} evaluation {k[1]}: {x}")
        d = spec["state"]
        if d is None:
            if got:
                fail(("firings",), f"firing {k[0]} evaluation {k[1]}: no verified state to resolve its pairs")
            continue
        board = (d.get("areas") or {}).get("jokers") or []
        shelf = (d.get("areas") or {}).get("shop_jokers") or []
        for p in got:
            sell = board[p["i"]] if _int(p["i"]) and 0 <= p["i"] < len(board) else None
            buy = shelf[p["slot"]] if _int(p["slot"]) and 0 <= p["slot"] < len(shelf) else None
            if sell is None or buy is None or \
                    (int(sell["sort_id"]), str(sell.get("center")), (sell.get("costs") or {}).get("sell_cost")) != \
                    (p["sell_sid"], p["sell_key"], p["sell_value"]) or \
                    (int(buy["sort_id"]), str(buy.get("center")), (buy.get("costs") or {}).get("cost")) != \
                    (p["buy_sid"], p["buy_key"], p["cost"]):
                fail(("firings",), f"firing {k[0]} evaluation {k[1]} pair {p.get('i')}: its sale or buy is not the "
                                   f"board card and shelf joker of the evaluation's state")


def _compare_fixtures(G: _Game, X: _Expected, fail) -> None:
    """One private replay fixture per anchor among the game's firings, each whole: its anchor row, firing, stop and
    reroll count, the lossless pre-firing snapshot equal to the verified state at the firing step (its engine hash the
    boundary hash), and the helper trace equal to the rebuilt helper sequence. A fixture at a visit that is not an
    anchor, a repeated one, or an anchor whose stop or reroll count differs from the firing fails."""
    from jackdaw.core.game import Game, _from_json
    fixtures = G.cap.get("fixtures") or []
    got: dict[int, dict] = {}
    for x in fixtures:
        v = x.get("visit") if isinstance(x, dict) else None
        if not _int(v) or v in got:
            fail(("fixtures",), f"a fixture at visit {v} is repeated or malformed")
            continue
        got[v] = x
    firing_visits = {f["visit"] for f in X.firings}
    for v, a in G.anchors.items():
        if int(v) not in firing_visits:
            fail(("fixtures",), f"anchor visit {v} has no RR78 firing in this game")
    for v in sorted(set(got) | set(X.fixtures)):
        x, w = got.get(v), X.fixtures.get(v)
        if w is None:
            fail(("fixtures",), f"a fixture at visit {v}, which is not an anchor")
            continue
        if x is None:
            fail(("fixtures",), f"no private replay fixture for anchor visit {v}")
            continue
        a = w["anchor"]
        if (int(a.get("step", -1)), a.get("firing_stop"), int(a.get("rerolls", -1))) != \
                (w["step"], w["stop"], w["rerolls"]):
            fail(("fixtures",), f"fixture at visit {v}: the anchor's step, stop or rerolls are not the firing's")
        if w["snapshot"] is None or Game.from_dict(_from_json(w["snapshot"])).state_hash() != w["pre_hash"]:
            fail(("fixtures",), f"fixture at visit {v}: no verified pre-firing state at step {w['step']}")
            continue
        if canonical(x) != canonical(w):
            fail(("fixtures",), f"fixture at visit {v} differs from its rebuild{_diff(x, w)}")


def _hidden(G: _Game, bad: list) -> None:
    lab = G.lab
    try:
        rc.load_public(G.cap["hidden_path"])
        bad.append(f"{lab}: the scorer loader read a hidden part")
    except PermissionError:
        pass
    if G.pub.get("schema") != rc.SCHEMA + "/public" or G.hid.get("schema") != rc.SCHEMA + "/hidden":
        bad.append(f"{lab}: the artifact parts carry the wrong schema tags")
    bad += [f"{lab}: public part: {x}" for x in rc.public_doc_failures(G.pub)][:20]
    hb = G.hid.get("blobs") or {}
    nbad = sum(1 for h, v in hb.items() if rc.sha(v) != h)
    if nbad:
        bad.append(f"{lab}: {nbad} hidden blobs do not hash to their keys")
    allow = {"/".join(p) for p in rc.PUBLIC_ALLOWLIST}
    for r in G.rows:
        if r.get("public_schema_failures"):
            bad.append(f"{lab}: row {r['row']} was refused at the write boundary: {r['public_schema_failures'][0]}")
        st, hd = G.state(r), G.hidden(r)
        if st is None or hd is None:
            bad.append(f"{lab}: row {r['row']} has no artifact record pair to check the partition")
            continue
        tree, perm = hd.get("tree") or {}, hd.get("perm") or {}
        leaked = [p for p in allow if rc._get(tree, rc._path(p))[0]]  # noqa: SLF001
        held = {str(j.get("center")) for j in st.get("areas/jokers") or []}
        for f, j in rc.ROUND_TARGETS.items():
            if j in held and rc._get(tree, ("current_round", f))[0]:  # noqa: SLF001
                leaked.append(f"current_round/{f}")
        if leaked:
            bad.append(f"{lab}: row {r['row']}: allowlisted paths {sorted(leaked)[:3]} are in the hidden part")
        for p in rc.MULTISET_PATHS:
            k = rc._key(p)  # noqa: SLF001
            if k in st and sorted(perm.get(k) or []) != list(range(len(st[k]))):
                bad.append(f"{lab}: row {r['row']}: the {k} order permutation is not a permutation of its pool")


def _boundary(G: _Game, bad: list) -> None:
    for r in G.rows:
        want = boundary_of(G.g, r["step"], G.post)
        try:
            p, h = rc.record_state(G.pub, G.hid, r["public_ref"])
            ok = want is not None and rc.boundary_hash(p, h) == want
        except Exception:  # noqa: BLE001 (a record that cannot be reassembled fails the field)
            ok = False
        if not ok:
            bad.append(f"{G.lab}: row {r['row']} does not reassemble to the boundary hash at step {r['step']}")


# ------------------------------------------------------------------------------------------------ per game, runs
def game_failures(key: tuple[int, int], g: dict, capture_dir: Path | None, check_identity: bool = True) -> dict:
    """The per-game gate: (a), and with the capture on (c). {"archive": [...], "coverage": {field: [...]}}. An archive
    failure returns at once (no coverage); an unreadable capture is a failure of every coverage field."""
    out = {"archive": archive_failures(key, g, check_identity=check_identity)}
    if out["archive"] or not (g.get("round32") or {}).get("capture"):
        return out
    try:
        cap = load_capture(g, capture_dir)
    except CaptureUnreadable as e:
        out["coverage"] = {f: [f"copy {key[0]} deal {key[1]}: {e}"[:500]] for f in COVERAGE_FIELDS}
        return out
    out["coverage"] = coverage_failures(key, g, cap)
    return out


def passed(res: dict) -> bool:
    return not res["archive"] and not any((res.get("coverage") or {}).values())


# ------------------------------------------------------------------------------------------------ accepted games
# A dispatcher OUT (scripts/round32_dispatch.py): `launch.json` (the binding every attempt must match), `ledger.jsonl`
# (one row per finished, failed, crashed, terminated, late or capped game), `invalid.json` (written when an archive,
# reference or identity mismatch invalidates the pass), and `manifest.json` (written at every exit of `run`). Each
# attempt on the OUT is one host-ledger row that opens it, a `start` (a launch) or a `refuse` (a same-binding resume the
# caps refused), and a launch closes with exactly one `stop` (written by `run`) or `settle` (a killed launch charged
# after its processes were verified gone). Unchecked outputs stay under `<cell>/staged/`; a game reaches `<cell>/ckpt/`,
# `<cell>/capture/` and `<cell>/coverage/` only after its archive gate passed, and its ledger row (status "pass") is the
# immutable acceptance record: the line's sha256, each capture part's file and sha256 (or its bound absence), and the
# coverage receipt's file and sha256. Every reader of accepted games goes through `accepted_games`, and every reader of
# the run's state through `run_status`.
MODE_CELLS = {"identity": ("off", "on"), "production": ("census", "rest")}   # the cells a launch of each mode writes
CAPPED = ("deadline", "disk_cap")
FINAL = ("complete", "capped")          # the dispositions certification (complete) and the analysis may use
RUN_STATES = ("invalid", "refused", "unlaunched", "open", "incomplete", "inconsistent", "interrupted", "capped",
              "complete")
DISPOSITION = {"interrupted": "resumable"}   # A2 item 1: an interrupted run is resumable, never a final prefix
RAISES = ("invalid", "refused", "unlaunched", "open", "incomplete")   # states the snapshot refuses outright


def ledger_rows(out: Path) -> list[dict]:
    led = Path(out) / "ledger.jsonl"
    return [json.loads(x) for x in led.read_text().splitlines() if x.strip()] if led.exists() else []


def _invalid(out: Path, rows: list[dict]) -> dict | None:
    """The first failure that invalidates the pass (`invalid.json`, else the first failed ledger row), or None."""
    if (out / "invalid.json").exists():
        return json.loads((out / "invalid.json").read_text())
    return next((r for r in rows if r.get("status") == "fail"), None)


def _this_platform() -> str:
    return "mac" if sys.platform == "darwin" else "linux"


def run_status(out: Path, host_ledger: Path | None = None) -> dict:
    """The one state of a dispatcher OUT (code review r3, process note: every reader calls this function and none parses
    ledger rows itself). Derived from the OUT's files and the bound host ledger (`host_ledger` overrides the binding's:
    the one explicitly bound copy of another machine's campaign ledger, `round32_dispatch.ledger_failures`):
    - "invalid": `invalid.json` or a failed acceptance row (an archive, reference, identity or pin mismatch);
    - "refused": evidence that contradicts the launch binding: an acceptance row of a cell this mode never writes, an
      attempt at another head, mode or host, a launch closed twice, a stop or settle with no start, or (identity) a
      host ledger that is not the campaign ledger and a launch row without its mode;
    - "unlaunched": no binding, or no attempt of this OUT in the host ledger;
    - "open": a launch with no stop or settle row (still running, or killed and not yet settled);
    then, from the latest attempt (the last `start` or `refuse` row of this OUT, in ledger order):
    - "capped": a `refuse` row (a same-binding resume the caps refused: its `cap` evidence), or a stop closed by the
      deadline or the disk cap;
    - "interrupted": a launch closed `interrupted` (a worker crash, a broken pipe, a worker EOF) or settled (killed);
      resumable while the caps permit (A2 item 1), so its disposition is "resumable", never final;
    - "inconsistent": a stop whose manifest is another attempt's or names another closure (non-final);
    - "complete": a stop closed `complete` with a complete manifest; "incomplete": any other stop.
    Returns {"status", "disposition" (`DISPOSITION` applied: what the snapshot and the readers see), "why", "mode",
    "platform", "head", "host", "host_ledger", "attempt" (the latest attempt's run ID), "closure" ("stop", "settle" or
    "refusal"), "closed", "attempts" (run IDs in ledger order), "charge_seconds" (active seconds the attempts charged),
    "cap" (the refusal's cap evidence), "ledger_sha256"}."""
    out = Path(out).expanduser().resolve()
    rows = ledger_rows(out)
    led_f = out / "ledger.jsonl"
    st: dict = {"status": None, "disposition": None, "why": None, "mode": None, "platform": None, "head": None,
                "host": None, "host_ledger": None, "attempt": None, "closure": None, "closed": None, "attempts": [],
                "charge_seconds": 0.0, "cap": None,
                "ledger_sha256": hashlib.sha256(led_f.read_bytes()).hexdigest() if led_f.exists() else None}

    def done(status: str, why=None) -> dict:
        st.update(status=status, disposition=DISPOSITION.get(status, status), why=why)
        return st
    if (bad := _invalid(out, rows)) is not None:
        return done("invalid", bad)
    if not (out / "launch.json").exists():
        return done("unlaunched", "no launch binding")
    bind = json.loads((out / "launch.json").read_text())
    mode, platform, head = bind.get("mode"), bind.get("platform"), bind.get("head")
    st.update(mode=mode, platform=platform, head=head)
    if mode not in MODE_CELLS:
        return done("refused", f"the launch binding's mode {mode!r} is not {' or '.join(MODE_CELLS)}")
    if foreign := sorted({str(r.get("cell")) for r in rows} - set(MODE_CELLS[mode])):
        return done("refused", f"the acceptance ledger holds rows of cell {foreign}, which a {mode} launch never writes")
    led = Path(str(host_ledger or bind.get("host_ledger") or "")).expanduser()
    st["host_ledger"] = str(led)
    strict = mode == "identity"                    # what certification binds: the campaign ledger, full launch rows
    if strict:
        import round32_dispatch as D
        if bad := D.ledger_failures(led, _this_platform(), platform):
            return done("refused", bad[0])
    lines = [x for x in _host_lines(led) if x.get("out") and _same_path(x["out"], out)]
    opens = [x for x in lines if x.get("event") in ("start", "refuse")]
    ends: dict = {}
    for x in lines:
        if x.get("event") in ("stop", "settle"):
            if x.get("run_id") in ends:
                return done("refused", f"launch {x.get('run_id')} is closed twice in {led}")
            ends[x.get("run_id")] = x
    if stray := sorted(set(ends) - {x.get("run_id") for x in opens if x.get("event") == "start"}, key=str):
        return done("refused", f"launch {stray[0]} has a stop or settle row and no start row in {led}")
    if not opens:
        return done("unlaunched", f"no launch of this OUT in {led}")
    hosts, attempts = set(), []
    for a in opens:
        rid, end = a.get("run_id"), (ends.get(a.get("run_id")) if a.get("event") == "start" else a)
        host = a.get("host")
        if a.get("head") != head or not str(host or "").startswith(f"{platform}:"):
            return done("refused", f"launch {rid} ran on {host} at {a.get('head')}, not {platform} at {head}")
        for x in (a, end):
            m = None if x is None else x.get("mode")
            if x is not None and ((strict and m is None) or (m is not None and m != mode)):
                return done("refused", f"launch {rid}'s {x.get('event')} row is for mode {m!r}, not {mode}")
        if end is not None and end.get("host") != host:
            return done("refused", f"launch {rid} started on {host} and closed on {end.get('host')}")
        hosts.add(host)
        attempts.append({"run_id": rid, "end": end,
                         "closure": None if end is None else "refusal" if a.get("event") == "refuse" else end["event"]})
    if len(hosts) != 1:
        return done("refused", f"the launches ran on more than one host: {sorted(hosts, key=str)}")
    if still := [a["run_id"] for a in attempts if a["closure"] is None]:
        return done("open", f"launch {still[0]} has no stop row in {led}: the run is not finalized")
    latest = attempts[-1]
    end = latest["end"]
    st.update(host=hosts.pop(), attempt=latest["run_id"], closure=latest["closure"],
              attempts=[a["run_id"] for a in attempts],
              charge_seconds=sum(float(a["end"].get("active_seconds") or 0.0) for a in attempts
                                 if a["closure"] in ("stop", "settle")))
    if latest["closure"] == "refusal":
        st.update(closed=end.get("why"), cap=end.get("cap"))
        return done("capped", "a same-binding resume the caps refused")
    if latest["closure"] == "settle":
        st["closed"] = "settled"
        return done("interrupted", "the latest launch was killed and settled")
    closed = st["closed"] = end.get("closed")
    mf = out / "manifest.json"
    man = json.loads(mf.read_text()) if mf.exists() else {}
    if man.get("run_id") != latest["run_id"] or man.get("closed") != closed or \
            bool(man.get("complete")) != (closed == "complete"):
        return done("inconsistent", f"the manifest (run {man.get('run_id')}, closed {man.get('closed')!r}) is not the "
                                    f"latest attempt's (run {latest['run_id']}, closed {closed!r})")
    if closed == "complete":
        return done("complete")
    if closed in CAPPED:
        return done("capped")
    if closed == "interrupted":
        return done("interrupted", "a worker crash, broken pipe or worker exit interrupted the latest launch")
    return done("incomplete", f"the latest launch closed {closed!r}")


def _verify_file(f: Path, sha: str | None, what: str) -> bytes:
    if not f.exists():
        raise ValueError(f"{f}: {what} missing")
    raw = f.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError(f"{f}: {what} is not the bytes its acceptance record binds")
    return raw


def accepted_games(out: Path, cell: str = "block") -> dict[tuple[int, int], dict]:
    """The games a dispatcher OUT accepted in one cell ("block", "census" and "rest" are production; "off" and "on"
    identity), each re-verified against its acceptance record: {(copy, deal): {"line", "ledger", "capture_dir",
    "coverage"}}. Refuses (ValueError) an invalid pass, a game accepted twice, and any accepted file that is missing or
    not the bytes its record binds (the line, each capture part, the coverage receipt and the line hash it names). A
    part the record binds as absent (`absent`: missing when the game was published, code review r3 item 4) must still
    be absent. Reads no host-ledger evidence: the run's state is `run_status`'s."""
    out = Path(out)
    if (bad := _invalid(out, ledger_rows(out))) is not None:
        raise ValueError(f"{out}: the pass is invalid ({json.dumps(bad)[:300]}); nothing is read")
    cells = ("block", "census", "rest") if cell in ("block", "census", "rest") else (cell,)
    sub = "" if cell in ("block", "census", "rest") else cell
    games: dict[tuple[int, int], dict] = {}
    for r in ledger_rows(out):
        if r.get("status") != "pass" or r.get("cell", "block") not in cells:
            continue
        key = (int(r["copy"]), int(r["deal"]))
        if key in games:
            raise ValueError(f"{out}: game {key} accepted twice")
        base = out / sub
        raw = _verify_file(base / "ckpt" / Path(r["file"]).name, r.get("sha256"), "accepted line")
        line = json.loads(raw)
        if (int(line["row"]["seed"]), bool((line.get("round32") or {}).get("capture"))) != \
                (key[1], bool(r.get("capture", cell != "off"))):
            raise ValueError(f"{out}: game {key}: the accepted line is not this game or capture flag")
        parts = (line.get("round32") or {}).get("parts") or {}
        if parts != (r.get("parts") or {}):
            raise ValueError(f"{out}: game {key}: the line's capture parts are not the acceptance record's")
        absent = r.get("absent") or []
        if not set(absent) <= set(parts):
            raise ValueError(f"{out}: game {key}: the record binds the absence of a part the line does not declare")
        for part, meta in parts.items():
            if part in absent:
                if (base / "capture" / str(meta.get("file"))).exists():
                    raise ValueError(f"{out}: game {key}: capture part {part}, bound absent, now exists")
                continue
            _verify_file(base / "capture" / meta["file"], meta["sha256"], f"capture part {part}")
        cov = None
        if line["round32"]["capture"]:               # every capture-on line has a receipt, parts or not (r2 B4)
            c = r.get("coverage") or {}
            cov = json.loads(_verify_file(base / "coverage" / Path(str(c.get("file"))).name, c.get("sha256"),
                                          "coverage receipt"))
            if cov.get("record_sha256") != r["sha256"] or set(cov.get("fields") or {}) != set(COVERAGE_FIELDS) or \
                    [cov.get("copy"), cov.get("deal")] != list(key):
                raise ValueError(f"{out}: game {key}: the coverage receipt is stale (another line, game or field set)")
            if absent and not all(cov["fields"][f] for f in COVERAGE_FIELDS):
                raise ValueError(f"{out}: game {key}: a part is bound absent but the receipt passes a field")
        elif r.get("coverage") is not None:
            raise ValueError(f"{out}: game {key}: a capture-off line with a coverage receipt")
        games[key] = {"line": line, "ledger": r, "capture_dir": base / "capture", "coverage": cov}
    return games


def coverage_receipt(key: tuple[int, int], g: dict, capture_dir: Path) -> dict[str, list[str]]:
    """The coverage verdict of one capture-on line, the same wherever its parts sit (code review r3 item 4): the
    staging gate and the snapshot's recheck both call this. A part that is missing, altered or malformed fails every
    field with a stable code naming the part, never a path. A pinned-list refusal propagates (SystemExit)."""
    lab = f"copy {key[0]} deal {key[1]}"
    try:
        cap = load_capture(g, Path(capture_dir))
    except CaptureUnreadable as e:                    # unreadable capture data blocks every field (plan 5(c))
        return {f: [f"{lab}: {e}"[:500]] for f in COVERAGE_FIELDS}
    try:
        return coverage_failures(key, g, cap)
    except Exception as e:  # noqa: BLE001 (a checker error is a field failure)
        return {f: [f"{lab}: coverage could not run ({type(e).__name__})"] for f in COVERAGE_FIELDS}


# ------------------------------------------------------------------------------------------------ the snapshot
# A finalized accepted-run snapshot (code review r2 B1 and B4): the one view of a dispatcher OUT that certification,
# the production receipt, the prefix and the analysis driver read. It is rebuilt from the files every time, never read
# from a summary; its disposition is `run_status`'s.
SNAPSHOT_SCHEMA = "round32-accepted-snapshot-v1"


def _sha_file(f: Path) -> str | None:
    return hashlib.sha256(Path(f).read_bytes()).hexdigest() if Path(f).exists() else None


def _host_lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()] if Path(path).is_file() else []


def _same_path(a, b) -> bool:
    return Path(str(a)).expanduser().resolve() == Path(str(b)).expanduser().resolve()


def accepted_snapshot(out: Path, recheck_coverage: bool = False, host_ledger: Path | None = None) -> dict:
    """The accepted-run snapshot of a dispatcher OUT. Returns {"doc": the JSON-ready snapshot, "games": {cell:
    accepted_games(out, cell)}} after checking, from the files:
    - the state (`run_status`, with `host_ledger` as its override): an invalid, refused, unlaunched, open or incomplete
      run raises; a complete, capped, resumable (interrupted) or inconsistent run is read, and only complete and capped
      are final (`FINAL`): every reader refuses the others;
    - every run ID that accepted a game is an attempt of this OUT in the bound host ledger;
    - every accepted game re-verified (`accepted_games`); with `recheck_coverage`, `coverage_receipt` re-run on the
      accepted parts and equal to the receipt's.
    `doc` (schema `round32-accepted-snapshot-v1`): {"schema", "out", "mode", "platform", "head", "host",
    "host_ledger", "run_ids", "manifest_run_id" (the latest attempt), "disposition", "closed", "closure",
    "ledger_sha256", "launch_sha256", "cells": {cell: {"copy:deal": {"line_sha256", "parts": {part: sha256},
    "coverage_sha256" (None: capture off), "coverage": {field: bool pass} (None: capture off), "run_id"}}}, "digest"};
    `digest` is the sha256 of the canonical doc without it. Production OUTs have one cell, "production" (the census and
    rest rows together); identity OUTs "off" and "on". Raises ValueError when any check fails."""
    out = Path(out).expanduser().resolve()
    st = run_status(out, host_ledger)
    if st["status"] == "invalid":
        raise ValueError(f"{out}: the pass is invalid ({json.dumps(st['why'])[:300]}); nothing is read")
    if st["status"] == "unlaunched" and not all((out / n).exists() for n in ("launch.json", "manifest.json")):
        raise ValueError(f"{out}: not a finished dispatcher OUT ({st['why']})")
    if st["status"] in RAISES:
        raise ValueError(f"{out}: the run is {st['status']}, not finalized: {st['why']}"[:1000])
    mode = st["mode"]
    cells = {"production": "block"} if mode == "production" else {"off": "off", "on": "on"}
    games = {c: accepted_games(out, cell) for c, cell in cells.items()}
    accepting = {g["ledger"].get("run_id") for c in games.values() for g in c.values()}
    if stray := sorted(accepting - set(st["attempts"]), key=str):
        raise ValueError(f"{out}: launch {stray[0]!r} accepted games but is no attempt of this OUT in "
                         f"{st['host_ledger']}")
    doc_cells: dict = {}
    for c, acc in games.items():
        doc_cells[c] = {}
        for key, g in sorted(acc.items()):
            r, cov = g["ledger"], g["coverage"]
            if recheck_coverage and cov is not None and \
                    canonical(coverage_receipt(key, g["line"], g["capture_dir"])) != canonical(cov["fields"]):
                raise ValueError(f"{out}: game {key}: coverage re-run on the accepted parts is not its receipt's")
            doc_cells[c][f"{key[0]}:{key[1]}"] = {
                "line_sha256": r["sha256"], "parts": {p: m["sha256"] for p, m in (r.get("parts") or {}).items()},
                "coverage_sha256": None if cov is None else r["coverage"]["sha256"],
                "coverage": None if cov is None else {f: not v for f, v in cov["fields"].items()},
                "run_id": r.get("run_id")}
    doc = {"schema": SNAPSHOT_SCHEMA, "out": str(out), "mode": mode, "platform": st["platform"], "head": st["head"],
           "host": st["host"], "host_ledger": st["host_ledger"],
           "run_ids": sorted(accepting | {st["attempt"]}, key=str), "manifest_run_id": st["attempt"],
           "disposition": st["disposition"], "closed": st["closed"], "closure": st["closure"],
           "ledger_sha256": st["ledger_sha256"], "launch_sha256": _sha_file(out / "launch.json"), "cells": doc_cells}
    doc["digest"] = hashlib.sha256(canonical(doc).encode()).hexdigest()
    return {"doc": doc, "games": games}


def verify_snapshot(doc: dict) -> list[str]:
    """A saved snapshot doc against its OUT now: the snapshot rebuilt from the files must be the same (its digest).
    Empty when it still holds."""
    try:
        again = accepted_snapshot(Path(doc["out"]), host_ledger=doc.get("host_ledger"))["doc"]
    except (ValueError, KeyError, TypeError, OSError) as e:
        return [f"the snapshot cannot be rebuilt: {e}"[:500]]
    return [] if again.get("digest") == doc.get("digest") else \
        [f"{doc['out']}: the accepted run changed since the snapshot (digest {str(doc.get('digest'))[:12]} -> "
         f"{again['digest'][:12]})"]


# ------------------------------------------------------------------------------------------------ the prefix file
def prefix_weights(passing) -> dict:
    """Plan 3.1 (Sol B6) for one field: `passing(key)` is True when the game is accepted and passes that field's
    coverage. Returns {"census_complete", "census_missing", "k", "prefix_deals", "combined_gate", "weights"}: when
    all 341 Ante 8 Boss arrivals pass, the longest complete-deal prefix of the 500 deals in hash order (k deals,
    arrival-complete deals included) is accepted, arrivals weigh 1 and each prefix non-arrival game 1,000 / k; a
    zero-length prefix keeps the census weights and withholds the combined gate; with an incomplete census the combined
    weights are withheld (`weights` None) and the missing games are listed."""
    rows = rss.round32_list("sample")
    arrivals = [(int(r["copy"]), int(r["deal"])) for r in rows if r["a8_boss_arrival"] == "1"]
    missing = [k for k in arrivals if not passing(k)]
    if missing:
        return {"census_complete": False, "census_missing": missing, "k": None, "prefix_deals": [],
                "combined_gate": False, "weights": None}
    by_deal: dict[int, list[dict]] = {}
    for r in rows:
        if r["in_500"] == "1":
            by_deal.setdefault(int(r["deal"]), []).append(r)
    order = sorted(by_deal, key=lambda d: int(by_deal[d][0]["hash_rank"]))
    k = 0
    for d in order:
        if not all(passing((int(r["copy"]), d)) for r in by_deal[d]):
            break
        k += 1
    weights = {key: 1.0 for key in arrivals}
    for d in order[:k]:
        for r in by_deal[d]:
            if r["a8_boss_arrival"] != "1":
                weights[(int(r["copy"]), d)] = 1000.0 / k
    return {"census_complete": True, "census_missing": [], "k": k, "prefix_deals": order[:k], "combined_gate": k > 0,
            "weights": weights}


def prefix_report(out: Path, snapshot: dict | None = None) -> dict:
    """The checked census and prefix per coverage field (schema `round32-prefix-v1`), computed from the finalized
    accepted-run snapshot of a production OUT (code review r2 B4: never from a printed status). A field's `blocked`
    games are accepted games whose coverage failed that field, with their design weight. Raises ValueError for a run
    the snapshot refuses (invalid, incomplete, or not production) and for a run that is not final (`FINAL`: a resumable
    interrupted run has no prefix until a refused resume caps it, A2 item 1)."""
    snap = snapshot or accepted_snapshot(out)
    doc = snap["doc"]
    if doc["mode"] != "production":
        raise ValueError(f"{doc['out']}: a prefix is computed for a production run only, not {doc['mode']}")
    if doc["disposition"] not in FINAL:
        raise ValueError(f"{doc['out']}: the run is {doc['disposition']}, not final ({' or '.join(FINAL)}): no prefix")
    acc = doc["cells"]["production"]
    design = {(int(r["copy"]), int(r["deal"])): float(r["design_weight"]) for r in rss.round32_list("sample")}
    fields = {}
    for field in COVERAGE_FIELDS:
        ok = {_pair(k) for k, g in acc.items() if g["coverage"] is not None and g["coverage"][field]}
        p = prefix_weights(lambda k, ok=ok: k in ok)
        fields[field] = {**p, "census_missing": [list(x) for x in p["census_missing"]],
                         "weights": None if p["weights"] is None else
                         {f"{a}:{b}": w for (a, b), w in sorted(p["weights"].items())},
                         "blocked": {f"{a}:{b}": design[(a, b)] for (a, b) in sorted({_pair(k) for k in acc} - ok)}}
    return {"schema": PREFIX_SCHEMA, "out": doc["out"], "snapshot_digest": doc["digest"],
            "run": {"status": doc["disposition"], "closed": doc["closed"], "ledger_sha256": doc["ledger_sha256"]},
            "fields": fields}


def _pair(s: str) -> tuple[int, int]:
    a, b = s.split(":")
    return int(a), int(b)


def read_prefix(path, snapshot: dict | None = None) -> dict:
    """The checked census and accepted prefix (plan 3.1) of `OUT/prefix.json` (schema `round32-prefix-v1`, written by
    `round32_dispatch.py prefix OUT`), recomputed from the finalized accepted-run snapshot of the OUT it names (or the
    given `snapshot`) and refused unless the file equals the recomputation (code review r2 B4: the file's printed status
    and digest are never trusted; an OUT invalidated, resumed or changed since the file was written refuses). Returns
    {"out", "run", "snapshot_digest", "fields": {field: {"census_complete", "census_missing", "k", "prefix_deals",
    "combined_gate", "weights", "blocked"}}} for every field of COVERAGE_FIELDS, game keys as (copy, deal) tuples:
    - `census_complete`: all 341 Ante 8 Boss arrivals are accepted and pass this field's coverage;
    - `census_missing`: the arrivals that are not (list of keys);
    - `k`: the accepted complete-deal prefix of the 500 deals in hash order (None with an incomplete census);
      `prefix_deals` its deals in order;
    - `combined_gate`: census complete and k > 0 (a zero-length prefix supports the census readout only);
    - `weights`: {key: weight} (arrivals 1.0, each prefix non-arrival 1000 / k), None with an incomplete census;
    - `blocked`: {key: design weight (1 arrival, 2 other)} of the accepted games whose coverage failed this field; their
      exposure is unknown, never zero, and keeps that weight in the coverage bounds.
    Raises ValueError for a file of another schema, one that differs from the recomputation, or a run the snapshot
    refuses."""
    doc = json.loads(Path(path).read_text())
    if not isinstance(doc, dict) or doc.get("schema") != PREFIX_SCHEMA:
        raise ValueError(f"{path}: schema {doc.get('schema') if isinstance(doc, dict) else None!r} is not "
                         f"{PREFIX_SCHEMA}")
    snap = snapshot or accepted_snapshot(Path(str(doc.get("out"))))
    if snap["doc"]["out"] != doc.get("out"):
        raise ValueError(f"{path}: names {doc.get('out')}, not the snapshot's {snap['doc']['out']}")
    fresh = prefix_report(Path(snap["doc"]["out"]), snap)
    if canonical(fresh) != canonical(doc):
        raise ValueError(f"{path}: not the prefix of the accepted run now (stale or altered); rewrite it with "
                         f"`round32_dispatch.py prefix`")
    fields = {}
    for f, x in fresh["fields"].items():
        fields[f] = {"census_complete": x["census_complete"],
                     "census_missing": [tuple(m) for m in x["census_missing"]], "k": x["k"],
                     "prefix_deals": [int(d) for d in x["prefix_deals"]], "combined_gate": x["combined_gate"],
                     "weights": None if x["weights"] is None else {_pair(k): float(v) for k, v in x["weights"].items()},
                     "blocked": {_pair(k): float(v) for k, v in x["blocked"].items()}}
    return {"out": fresh["out"], "run": fresh["run"], "snapshot_digest": fresh["snapshot_digest"], "fields": fields}


def _games(out: Path, cell: str, raw: bool) -> dict[tuple[int, int], tuple[dict, Path]]:
    """{key: (line, capture dir)}: a dispatcher OUT's accepted games (re-verified; an invalid pass refuses), or, with
    `raw`, every line under OUT/ckpt (an ad-hoc folder, outside any acceptance)."""
    if raw:
        return {k: (g, Path(out) / "capture") for k, g in read_games(Path(out)).items()}
    if not (Path(out) / "ledger.jsonl").exists():
        raise SystemExit(f"{out}: no dispatcher ledger; pass --raw to read an ad-hoc folder")
    try:
        return {k: (x["line"], x["capture_dir"]) for k, x in accepted_games(Path(out), cell).items()}
    except ValueError as e:
        raise SystemExit(str(e)) from None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", choices=("archive", "coverage", "onoff"))
    ap.add_argument("out")
    ap.add_argument("on_out", nargs="?", help="onoff --raw: the capture-on folder")
    ap.add_argument("--cell", default="block", help="the dispatcher cell (block = production)")
    ap.add_argument("--raw", action="store_true", help="read lines outside a dispatcher's acceptance")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    res: dict = {}
    if a.mode == "onoff":
        if a.raw:
            off, on = _games(Path(a.out), "off", True), _games(Path(a.on_out), "on", True)
        else:
            off, on = _games(Path(a.out), "off", False), _games(Path(a.out), "on", False)
        if set(off) != set(on):
            raise SystemExit(f"off and on hold different games: {sorted(set(off) ^ set(on))[:5]}")
        res = {f"{k[0]}:{k[1]}": onoff_failures(f"copy {k[0]} deal {k[1]}", off[k][0], on[k][0]) for k in sorted(off)}
    else:
        games = _games(Path(a.out), a.cell, a.raw)
        for k in sorted(games):
            g, cdir = games[k]
            if a.mode == "archive":
                res[f"{k[0]}:{k[1]}"] = archive_failures(k, g)
            else:
                try:
                    res[f"{k[0]}:{k[1]}"] = coverage_failures(k, g, load_capture(g, cdir))
                except CaptureUnreadable as e:
                    res[f"{k[0]}:{k[1]}"] = {f: [str(e)] for f in COVERAGE_FIELDS}
    bad = {k: v for k, v in res.items() if (any(v.values()) if isinstance(v, dict) else v)}
    print(json.dumps({"mode": a.mode, "games": len(res), "failing": len(bad), "failures": bad}, indent=1)[:20000])
    if a.json:
        Path(a.json).write_text(json.dumps({"mode": a.mode, "games": len(res), "results": res}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
