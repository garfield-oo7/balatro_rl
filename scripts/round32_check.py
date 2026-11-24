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
    Raises CaptureUnreadable for a missing, altered or malformed part."""
    parts = (g.get("round32") or {}).get("parts") or {}
    if not parts:
        return None
    out = {}
    for part, meta in parts.items():
        try:
            f = Path(capture_dir) / meta["file"]
            raw = f.read_bytes()
        except (OSError, KeyError, TypeError) as e:
            raise CaptureUnreadable(f"capture part {part}: {type(e).__name__}: {e}") from None
        if hashlib.sha256(raw).hexdigest() != meta.get("sha256"):
            raise CaptureUnreadable(f"{f}: not the bytes the line binds")
        try:
            out[part] = json.loads(gzip.decompress(raw))
        except (OSError, ValueError, EOFError) as e:
            raise CaptureUnreadable(f"{f}: not a gzip JSON part ({type(e).__name__})") from None
        out[part + "_path"] = f
    for part in ("records", "public", "hidden"):
        if not isinstance(out.get(part), dict):
            raise CaptureUnreadable(f"no {part} part")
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
    """Plan 5(c) per field. `anchors`: this game's rr78_replay20 rows by visit (default: from the pinned list). Never
    raises: missing or malformed capture data is a failure of the fields it blocks (code review r1 B3), and the game
    keeps its weight."""
    lab = f"copy {key[0]} deal {key[1]}"
    out: dict[str, list[str]] = {f: [] for f in COVERAGE_FIELDS}
    if cap is None:
        for f in COVERAGE_FIELDS:
            out[f].append(f"{lab}: no capture parts")
        return out
    try:
        if anchors is None:
            anchors = rc.anchors_for(*key)
        G = _Game(key, g, cap, anchors)
        if not isinstance(G.rows, list):
            raise TypeError("the records part has no decision rows")
    except Exception as e:  # noqa: BLE001 (a capture the checker cannot read blocks every field)
        for f in COVERAGE_FIELDS:
            out[f].append(f"{lab}: capture unreadable ({type(e).__name__}: {e})"[:500])
        return out
    for f in COVERAGE_FIELDS:
        try:
            CHECKS[f](G, out[f])
        except Exception as e:  # noqa: BLE001 (malformed or missing data blocks the field; it never raises)
            out[f].append(f"{lab}: {f}: malformed or missing capture data ({type(e).__name__}: {e})"[:500])
    return out


def _bits(x, n: int | None = None) -> bool:
    return isinstance(x, str) and set(x) <= {"0", "1"} and (n is None or len(x) == n)


def _int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _decisions(G: _Game, bad: list) -> None:
    lab, rows = G.lab, G.rows
    by = collections.defaultdict(list)
    n_pub, n_hid = len(G.pub["records"]), len(G.hid["records"])
    if not (len(rows) == n_pub == n_hid):
        bad.append(f"{lab}: {len(rows)} decision rows, {n_pub} public and {n_hid} hidden artifact records")
    keys = set()
    for i, r in enumerate(rows):
        by[(r["step"], r["kind"])].append(r)
        k = (r["step"], r["order"])
        if r.get("row") != i or k in keys:
            bad.append(f"{lab}: row {i} is out of order or duplicates (step {r['step']}, order {r['order']})")
        keys.add(k)
        ref = r.get("public_ref")
        if not _int(ref) or not 0 <= ref < n_pub or ref >= n_hid:
            bad.append(f"{lab}: row {r['row']} has no public artifact reference")
            continue
        prec, hrec = G.pub["records"][ref], G.hid["records"][ref]
        want = [r["copy"], r["deal"], r["step"], r["order"], r["kind"]]
        if prec.get("key") != want or hrec.get("key") != want or [r["copy"], r["deal"]] != list(G.key) or \
                rc.public_sha(prec["parts"]) != r.get("public_sha256"):
            bad.append(f"{lab}: row {r['row']} public reference or hash does not match its artifact record")
        res = r.get("resolved")
        if res is None:
            bad.append(f"{lab}: row {r['row']} has no resolved action")
            continue
        table = r.get("table") or []
        for what, d in (("resolved", res), ("proposal", r.get("proposal"))):
            if d is None:
                continue
            j = d.get("index")
            if not _int(j) or not 0 <= j < len(table) or table[j] != [d.get("type"), d.get("entity"), d.get("cards")]:
                bad.append(f"{lab}: row {r['row']} {what} descriptor is not its table entry")
        if G.tidx.get(r["step"]) != res.get("index"):
            bad.append(f"{lab}: row {r['row']} resolved index {res.get('index')} is not the trace's at step "
                       f"{r['step']}")
    for e in G.events:
        if not r29.is_int(e.get("step")):
            bad.append(f"{lab}: a shop or pack event without its step")
            continue
        s = e["step"]
        if e.get("rule") == "" and e.get("action") != "NextRound" and not by.get((s, "a")):
            bad.append(f"{lab}: network {e['action']} at step {s} has no kind a row")
        if e.get("rule") == "" and e.get("action") == "NextRound" and not by.get((s, "c")):
            bad.append(f"{lab}: NextRound at step {s} has no kind c row")
        if e.get("rule") == "RR" and e.get("action") == "Reroll" and not by.get((s + 1, "b")):
            bad.append(f"{lab}: RR78 reroll at step {s} has no kind b row")
        hit = by.get((s, "a")) or by.get((s, "b")) or by.get((s, "c")) or []
        if hit and NAMES.get(e.get("action")) is not None:
            res = hit[-1].get("resolved") or {}
            if res.get("type") != NAMES[e["action"]] or (res.get("entity_key") and e.get("key") and
                                                         res["entity_key"] != e["key"]):
                bad.append(f"{lab}: the action at step {s} is not its event's {e['action']} {e.get('key', '')}")
    exits = sorted(e["step"] for e in G.events if e.get("rule") == "" and e.get("action") == "NextRound")
    props = [r for r in rows if r["kind"] == "a" and (r.get("proposal") or {}).get("type") == rc.NEXT_ROUND]
    if len(props) != len(exits):
        bad.append(f"{lab}: {len(props)} exit proposals for {len(exits)} network exits")
    ao_by_visit = {int(a["visit"]): int(a.get("swaps", 0)) for a in G.g.get("ao_log", [])}
    for p, x in zip(props, exits):
        helpers = [e for e in G.events if p["step"] <= e["step"] < x]
        if any(e.get("rule") == "" for e in helpers):
            bad.append(f"{lab}: a network action between the exit proposal at {p['step']} and NextRound at {x}")
        if len(helpers) + ao_by_visit.get(int(p["visit"] or -1), 0) != x - p["step"]:
            bad.append(f"{lab}: the steps between the exit proposal at {p['step']} and NextRound at {x} are not RR78 "
                       f"and AO helper steps")
    for r in rows:
        if r["kind"] == "b" and (r.get("rr_firing") is None or r.get("rr_next") is None):
            bad.append(f"{lab}: kind b row {r['row']} without its firing key or next decision")


def _offer_ids(G: _Game, bad: list) -> None:
    lab = G.lab
    for r in G.rows:
        st = G.state(r)
        if st is None:
            bad.append(f"{lab}: row {r['row']} has no public state to resolve its offers")
            continue
        for o in r["shelf"]:
            area = st.get(f"areas/{o['area']}") or []
            if o["slot"] >= len(area) or int(area[o["slot"]]["sort_id"]) != o["sort_id"]:
                bad.append(f"{lab}: row {r['row']} offer {o['sort_id']} does not resolve to {o['area']}[{o['slot']}]")
        for what in ("resolved", "proposal"):
            res = r.get(what) or {}
            t, e = res.get("type"), res.get("entity")
            area = rc.ENTITY_AREA.get(t)
            if area is not None and e is not None:
                cards = st.get(f"areas/{area}") or []
                if e >= len(cards) or int(cards[e]["sort_id"]) != res.get("entity_sid"):
                    bad.append(f"{lab}: row {r['row']} {what} entity {e} is not sort_id {res.get('entity_sid')}")
            if res.get("cards") is not None:
                hand = st.get("areas/hand") or []
                want = [int(hand[i]["sort_id"]) if i < len(hand) else None for i in res["cards"]]
                if res.get("card_sids") != want:
                    bad.append(f"{lab}: row {r['row']} {what} cards do not resolve to their sort_ids")


def _shelves(G: _Game, bad: list) -> None:
    lab, rec = G.lab, G.rec
    sh = collections.defaultdict(set)
    rows = {r["row"]: r for r in G.rows}
    for s in rec["shelves"]:
        sh[s["reason"]].add(s["step"])
        r = rows.get(s.get("row"))
        st = None if r is None else G.state(r)
        if r is None or st is None or (s["step"], s["order"], s["kind"]) != (r["step"], r["order"], r["kind"]):
            bad.append(f"{lab}: shelf row at step {s.get('step')} names no decision row with its state")
            continue
        actual = rc.shelf_of({"areas": {a.split("/")[1]: st.get(a) or [] for a in
                                        ("areas/shop_jokers", "areas/shop_booster", "areas/shop_vouchers")}})
        if s["offers"] != actual or r["shelf"] != actual or s["dollars"] != r["dollars"]:
            bad.append(f"{lab}: the {s['reason']} shelf at step {s['step']} is not the shelf of its state")
    n_visits = int(G.g["row"].get("shop_visits", -1))
    if len(sh["entry"]) != n_visits:
        bad.append(f"{lab}: {len(sh['entry'])} entry shelves for {n_visits} shop visits")
    for e in G.events:
        s = e.get("step")
        if e.get("action") == "Reroll" and e.get("phase") == "shop":
            want = "after_network_reroll" if e.get("rule") == "" else "after_rr78_reroll"
            if s + 1 not in sh[want]:
                bad.append(f"{lab}: {e.get('rule') or 'network'} reroll at step {s} has no {want} shelf")
        if e.get("action") == "NextRound" and e.get("rule") == "" and s not in sh["post_scripted_exit"]:
            bad.append(f"{lab}: exit at step {s} has no post-scripted shelf")
    n_exit = sum(1 for e in G.events if e.get("action") == "NextRound" and e.get("rule") == "")
    if len(sh["proposed_exit"]) != n_exit:
        bad.append(f"{lab}: {len(sh['proposed_exit'])} proposed-exit shelves for {n_exit} exits")
    for prev, nxt in zip(G.rows, G.rows[1:]):        # transitions across one executed action
        res = prev.get("resolved") or {}
        if nxt["step"] != prev["step"] + 1 or res.get("index") is None:
            continue
        a = {o["sort_id"]: o for o in prev["shelf"]}
        b = {o["sort_id"]: o for o in nxt["shelf"]}
        if res["type"] == rc.REROLL:
            ja = {s for s, o in a.items() if o["area"] == "shop_jokers"}
            jb = {s for s, o in b.items() if o["area"] == "shop_jokers"}
            if ja & jb or {s for s in a if s not in ja} != {s for s in b if s not in jb}:
                bad.append(f"{lab}: the shelf transition across the reroll at step {prev['step']} is not a reroll")
        elif res["type"] in (rc.BUY, rc.BUY_AND_USE, rc.OPEN, rc.REDEEM):
            if set(a) - set(b) != {res.get("entity_sid")} or set(b) - set(a):
                bad.append(f"{lab}: the shelf transition across the {res['type']} at step {prev['step']} is not that "
                           f"purchase alone")


def _packs(G: _Game, bad: list) -> None:
    lab = G.lab
    for r in G.rows:
        st = G.state(r)
        if st is None:
            bad.append(f"{lab}: row {r['row']} has no public state to check its pack")
            continue
        pk, spk = r.get("pack"), st.get("pack")
        if (pk is None) != (spk is None) or (r["phase"] == "pack_opening" and pk is None):
            bad.append(f"{lab}: row {r['row']} pack {'missing' if pk is None else 'present'} against its state")
            continue
        if pk is None:
            continue
        if [c["sort_id"] for c in pk["contents"]] != [int(c["sort_id"]) for c in st.get("areas/pack_cards") or []] or \
                pk["contents"] != [rc.card_brief(c) for c in st.get("areas/pack_cards") or []]:
            bad.append(f"{lab}: row {r['row']} pack contents differ from its state")
        if [c["sort_id"] for c in pk["dealt_hand"]] != [int(c["sort_id"]) for c in st.get("areas/hand") or []]:
            bad.append(f"{lab}: row {r['row']} dealt hand differs from its state")
        if (pk.get("kind"), pk.get("choices_remaining"), pk.get("return_phase")) != \
                (spk.get("kind"), spk.get("choices_remaining"), spk.get("return_phase")):
            bad.append(f"{lab}: row {r['row']} pack kind, picks or return phase differ from its state")


ALLOWED_FATES = ("bought", "opened", "redeemed", "picked", "rerolled_away", "left_at_exit", "not_picked")
ACT_FATE = {"bought": (rc.BUY, rc.BUY_AND_USE), "opened": (rc.OPEN,), "redeemed": (rc.REDEEM,), "picked": (rc.PICK,)}


def _reconcile(G: _Game, bad: list) -> None:
    lab, rec = G.lab, G.rec
    kinds = (rc.BUY, rc.BUY_AND_USE, rc.REDEEM, rc.OPEN, rc.PICK)
    ev = [(e["step"], NAMES[e["action"]], e.get("key", "")) for e in G.events if NAMES.get(e.get("action")) in kinds]
    ex = [(x["step"], x["type"], x["entity_key"]) for x in rec["executed"] if x["type"] in kinds]
    if sorted(ev) != sorted(ex):
        bad.append(f"{lab}: buys, redemptions, opens and picks do not reconcile one to one with their events")
    executed = {x["step"]: x for x in rec["executed"]}
    rows_at = collections.defaultdict(list)
    shown = collections.defaultdict(set)                 # sort_id -> rows that show it
    for r in G.rows:
        rows_at[r["step"]].append(r)
        for o in r["shelf"]:
            shown[o["sort_id"]].add(r["row"])
        for c in (r.get("pack") or {}).get("contents") or []:
            shown[c["sort_id"]].add(r["row"])
    offers = {o["sort_id"]: o for o in rec["offers"]}
    if set(offers) != set(shown):
        bad.append(f"{lab}: {len(set(shown) - set(offers))} shown offers without a fate record, "
                   f"{len(set(offers) - set(shown))} fate records never shown")
    for sid, o in offers.items():
        pts = {p["row"] for p in o.get("points") or []}
        if pts != shown.get(sid, set()):
            bad.append(f"{lab}: offer {sid} points are not the rows that show it")
        evs = o.get("events") or []
        if o.get("fate") not in ALLOWED_FATES or not evs or evs[-1][1] != o["fate"]:
            bad.append(f"{lab}: offer {sid} fate {o.get('fate')} is not its last fate event")
            continue
        if o["fate"] == "rerolled_away" and o["area"] != "shop_jokers":
            bad.append(f"{lab}: offer {sid} in {o['area']} rerolled away")
        for s, f in evs:
            x = executed.get(s)
            last = (rows_at.get(s) or [None])[-1]
            if f in ACT_FATE:
                ok = x is not None and x["type"] in ACT_FATE[f] and x.get("entity_sid") == sid
            elif f == "rerolled_away":
                ok = x is not None and x["type"] == rc.REROLL and last is not None and \
                    any(q["sort_id"] == sid and q["area"] == "shop_jokers" for q in last["shelf"])
            elif f == "left_at_exit":
                ok = x is not None and x["type"] == rc.NEXT_ROUND and last is not None and \
                    any(q["sort_id"] == sid for q in last["shelf"])
            else:                                         # not_picked: a SkipPack, or the pack closed (step None)
                ok = (s is None and o["area"] == "pack_cards") or (
                    x is not None and x["type"] == rc.SKIP_PACK and last is not None and
                    any(c["sort_id"] == sid for c in (last.get("pack") or {}).get("contents") or []))
            if not ok:
                bad.append(f"{lab}: offer {sid} fate event {f} at step {s} has no matching action and shelf")
        if o["fate"] in ("bought", "opened", "redeemed", "picked", "rerolled_away"):
            s_end = evs[-1][0]
            if any(r["step"] > s_end for r in G.rows if r["row"] in shown.get(sid, set())):
                bad.append(f"{lab}: offer {sid} is shown after its fate {o['fate']} at step {s_end}")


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


EVAL_KEYS = ("outcome", "pairs_legal", "preflight_attempts", "passing", "n_offers", "n_jokers",
             *(f"inel_{x}" for x in ("class", "neg_capacity", "reserve", "stone", "unaffordable")))


def _firings(G: _Game, bad: list) -> None:
    lab, rec = G.lab, G.rec
    rr = G.g.get("rr_log", [])
    evals = [r for r in rr if r.get("kind") == "eval"]
    starts = [r for r in evals if int(r.get("k", -1)) == 0]
    fir = rec["rr_firings"]
    if len(fir) != len(starts):
        bad.append(f"{lab}: {len(fir)} firing records for {len(starts)} RR78 firings")
        return
    rows = {r["row"]: r for r in G.rows}
    pairs = collections.Counter((p.get("firing"), p.get("k")) for p in rec["r_pairs"])
    by_firing = collections.defaultdict(list)
    for r in evals:
        by_firing[(int(r["visit"]), int(r["step"]))].append(r)
    keys = set()
    for f, s0 in zip(fir, starts):
        key = f["key"]
        if key != f"{f['copy']}:{f['deal']}:{f['visit']}:{f['step']}" or [f["copy"], f["deal"]] != list(G.key) or \
                key in keys:
            bad.append(f"{lab}: firing {key} key malformed or repeated")
        keys.add(key)
        if f["step"] != int(s0["step"]) or f["stop"] != s0.get("firing_stop") or \
                f["rerolls"] != int(s0.get("firing_rerolls", -1)) or f["evaluations"] != int(s0.get("firing_evaluations", -1)):
            bad.append(f"{lab}: firing {key} differs from rr_log (step, stop, rerolls or evaluations)")
        logged = sorted(by_firing.get((int(f["visit"]), int(f["step"])), []), key=lambda r: int(r["k"]))
        if len(f["evals"]) != f["evaluations"] or len(logged) != f["evaluations"] or not f["evals"]:
            bad.append(f"{lab}: firing {key} has {len(f['evals'])} evaluation records for {f['evaluations']}")
        for k, e in enumerate(f["evals"]):
            want = "reroll" if k < f["rerolls"] else ("trade" if f["swap_k"] == k else f"stop:{f['stop']}")
            if e["k"] != k or e["rerolls_before"] != k or e["next"] != want:
                bad.append(f"{lab}: firing {key} evaluation {k} reroll count or next decision")
            lg = logged[k] if k < len(logged) else {}
            payload = e.get("eval") or {}
            if any(c not in payload for c in EVAL_KEYS) or any(
                    payload.get(c) != lg.get(c) for c in payload if c not in rc.EVAL_TIMING and c in lg) or \
                    e.get("outcome") != lg.get("outcome"):
                bad.append(f"{lab}: firing {key} evaluation {k} payload differs from rr_log")
            n = pairs.get((key, k), 0)
            if n != e.get("pairs") or n != lg.get("preflight_attempts"):
                bad.append(f"{lab}: firing {key} evaluation {k}: {n} R pair rows for "
                           f"{lg.get('preflight_attempts')} pre-flighted pairs")
            r = rows.get(e.get("decision_row"))
            if r is None or r.get("rr_firing") != key or r["kind"] != ("a" if k == 0 else "b") or \
                    (k == 0 and r["step"] != f["step"]) or (k > 0 and r.get("rr_k") != k) or \
                    (r.get("scripted_exclusions") or {}).get("k") != k:
                bad.append(f"{lab}: firing {key} evaluation {k} is not linked to its decision row")
        helpers = f["helpers"]
        if len(helpers) != f["steps"] or [h["step"] for h in helpers] != list(range(f["step"], f["step"] + f["steps"])):
            bad.append(f"{lab}: firing {key} helper steps are not the firing's {f['steps']} consecutive steps")
        n_rr = sum(1 for h in helpers if h.get("type") == rc.REROLL)
        if n_rr != f["rerolls"]:
            bad.append(f"{lab}: firing {key} has {n_rr} reroll helper steps for {f['rerolls']} rerolls")
        for h in helpers:
            if G.post.get(h["step"]) != h["hash_after"] or G.tidx.get(h["step"]) != h["trace_index"] or \
                    h.get("index") != h["trace_index"]:
                bad.append(f"{lab}: firing {key} helper step {h['step']} differs from the trace")
    if sum(pairs.values()) != len(rec["r_pairs"]) or {k for k, _ in pairs} - keys:
        bad.append(f"{lab}: R pair rows name firings that were not recorded")


def _fixtures(G: _Game, bad: list) -> None:
    from jackdaw.core.game import Game, _from_json
    lab, fixtures, anchors = G.lab, G.cap.get("fixtures") or [], G.anchors
    got: dict[int, dict] = {}
    for x in fixtures:
        v = int(x["visit"])
        if v in got or [x.get("copy"), x.get("deal")] != list(G.key):
            bad.append(f"{lab}: fixture at visit {v} is repeated or names another game")
        got[v] = x
    firings = {int(f["visit"]): f for f in G.rec["rr_firings"]}
    for v, a in anchors.items():
        x = got.get(int(v))
        if x is None:
            bad.append(f"{lab}: no private replay fixture for anchor visit {v}")
            continue
        f = firings.get(int(v))
        if int(x["step"]) != int(a["step"]) or f is None or int(f["step"]) != int(a["step"]) or x.get("firing") != f["key"]:
            bad.append(f"{lab}: fixture at visit {v} is at step {x['step']}, the archived firing at {a['step']}")
        want = boundary_of(G.g, int(a["step"]), G.post)
        if x["pre_hash"] != want or Game.from_dict(_from_json(x["snapshot"])).state_hash() != want:
            bad.append(f"{lab}: fixture at visit {v}: initial hash is not the boundary hash at step {a['step']}")
        if x.get("stop") != a.get("firing_stop") or int(x.get("rerolls", -1)) != int(a.get("rerolls", -2)):
            bad.append(f"{lab}: fixture at visit {v}: stop or reroll count differs from the anchor")
        ht = x.get("helper_trace") or []
        if f is None or ht != f["helpers"] or len(ht) != f["steps"]:
            bad.append(f"{lab}: fixture at visit {v}: the helper trace is not the firing's complete helper sequence")
        for h in ht:
            if G.post.get(h["step"]) != h["hash_after"] or G.tidx.get(h["step"]) != h["trace_index"]:
                bad.append(f"{lab}: fixture at visit {v}: helper step {h['step']} differs from the trace")
    for v in got:
        if v not in anchors:
            bad.append(f"{lab}: a fixture at visit {v}, which is not an anchor")


def _masks(G: _Game, bad: list) -> None:
    """Every row's engine mask facts, targeting facts and the three mask layers, against its table and actions."""
    lab = G.lab
    for r in G.rows:
        tg, m, table = r.get("targeting") or {}, r.get("masks") or {}, r.get("table") or []
        n = len(table)
        tm, em = tg.get("type_mask"), tg.get("entity_masks")
        if not _bits(tm) or not isinstance(em, dict) or not all(_bits(v) for v in em.values()) or \
                not _bits(tg.get("card_mask")) or not (_int(tg.get("min_select")) and _int(tg.get("max_select"))) or \
                tg["min_select"] > tg["max_select"] or not (tg.get("forced_card") is None or _int(tg["forced_card"])):
            bad.append(f"{lab}: row {r['row']} engine mask facts are missing or malformed")
            continue
        for area in ("consumables", "pack_cards"):
            for x in tg.get(area) or []:
                if "error" not in x and not (_int(x.get("min")) and _int(x.get("max")) and x["min"] <= x["max"]
                                             and isinstance(x.get("needs"), bool)):
                    bad.append(f"{lab}: row {r['row']} target facts of {area}[{x.get('i')}] are malformed")
        off = [i for i, (t, e, c) in enumerate(table) if not t < len(tm) or tm[t] != "1" or
               (e is not None and str(t) in em and (e >= len(em[str(t)]) or em[str(t)][e] != "1"))]
        if off:
            bad.append(f"{lab}: row {r['row']}: {len(off)} table entries are off in the engine mask facts")
        res = r.get("resolved") or {}
        if not _int(res.get("type")) or res["type"] >= len(tm) or tm[res["type"]] != "1":
            bad.append(f"{lab}: row {r['row']}: the resolved action is off in the engine type mask")
        net = m.get("network")
        if not (m.get("base_read") is True and m.get("base_prefix") is True and m.get("base") == "1" * n and
                r.get("base_mask") == m["base"] and
                (_bits(m.get("wrapper"), n) or (m.get("wrapper") is None and r["kind"] == "b")) and
                (net == "not_applicable" if r["kind"] != "a" else (_bits(net, n) and r.get("net_mask") == net))):
            bad.append(f"{lab}: row {r['row']} base, wrapper or network mask is missing or malformed")


def _values(G: _Game, bad: list) -> None:
    """The row values the rules read, against the reassembled state, the cash-outs and the archived blinds."""
    lab = G.lab
    blinds = G.g.get("blinds")
    if not isinstance(blinds, list) or not blinds:
        bad.append(f"{lab}: no archived blinds stream to join the next blind")
        blinds = []
    cash = [c for c in G.rec.get("cashouts") or []]
    for r in G.rows:
        st, hd = G.state(r), G.hidden(r)
        if st is None or hd is None:
            bad.append(f"{lab}: row {r['row']} has no artifact record to check its values")
            continue
        try:
            full = rc.reassemble(st, hd)
        except Exception:  # noqa: BLE001
            bad.append(f"{lab}: row {r['row']} does not reassemble")
            continue
        g, cr, areas = full.get("game") or {}, full.get("current_round") or {}, full.get("areas") or {}
        want = {"dollars": g.get("dollars"), "interest_cap": g.get("interest_cap"),
                "interest_amount": g.get("interest_amount"), "joker_slots": g.get("joker_slots"),
                "consumable_slots": g.get("consumable_slots"), "reroll_cost": cr.get("reroll_cost"),
                "free_rerolls": cr.get("free_rerolls"), "jokers_held": len(areas.get("jokers") or []),
                "consumables_held": len(areas.get("consumables") or []), "phase": full.get("phase"),
                "joker_sale_values": [(c.get("costs") or {}).get("sell_cost") for c in areas.get("jokers") or []],
                "consumable_sale_values": [(c.get("costs") or {}).get("sell_cost")
                                           for c in areas.get("consumables") or []]}
        diff = sorted(k for k, v in want.items() if r.get(k) != v or (k != "phase" and not (
            _int(r.get(k)) or isinstance(r.get(k), list))))
        no_int = bool((full.get("modifiers") or {}).get("no_interest"))
        d, cap_, amt = r.get("dollars"), r.get("interest_cap"), r.get("interest_amount")
        if not diff and r.get("interest_now") != (0 if (d < 5 or no_int) else amt * min(d // 5, cap_ // 5)):
            diff.append("interest_now")
        nxt = next((c for c in cash if c["step"] > r["step"]), None)
        if r.get("interest_next_cashout") != ("unavailable" if nxt is None else nxt["interest"]):
            diff.append("interest_next_cashout")
        if diff:
            bad.append(f"{lab}: row {r['row']} values {diff[:4]} differ from its state")
        nb, cell = rc.next_blind_of(full)
        arch = next((b for b in blinds if r29.is_int(b.get("entry_step")) and b["entry_step"] > r["step"]), None)
        if (r.get("next_blind"), r.get("next_cell")) != (nb, cell) or nb is None or arch is None or \
                arch.get("blind_no") != nb or f"A{arch.get('ante')}_{arch.get('slot')}" != cell or \
                r.get("ante") != arch.get("ante"):
            bad.append(f"{lab}: row {r['row']} next blind {r.get('next_cell')} does not join the archived progression")


CHECKS = {"decisions": _decisions, "offer_ids": _offer_ids, "shelves": _shelves, "packs": _packs,
          "reconcile": _reconcile, "hidden": _hidden, "boundary": _boundary, "firings": _firings,
          "fixtures": _fixtures, "masks": _masks, "values": _values}
assert set(CHECKS) == set(COVERAGE_FIELDS)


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
# A dispatcher OUT (scripts/round32_dispatch.py): `ledger.jsonl` (one row per finished, failed, terminated, late or
# capped game), `invalid.json` (written when an archive, reference or identity mismatch invalidates the pass), and
# `manifest.json` (written at every exit). Unchecked outputs stay under `<cell>/staged/`; a game reaches `<cell>/ckpt/`,
# `<cell>/capture/` and `<cell>/coverage/` only after its archive gate passed, and its ledger row (status "pass") is
# the immutable acceptance record: the line's sha256, each capture part's file and sha256, and the coverage receipt's
# file and sha256. Every reader goes through `accepted_games`.
RUN_READABLE = ("complete", "capped", "interrupted", "incomplete")
CAPPED = ("deadline", "disk_cap")


def ledger_rows(out: Path) -> list[dict]:
    led = Path(out) / "ledger.jsonl"
    return [json.loads(x) for x in led.read_text().splitlines() if x.strip()] if led.exists() else []


def run_status(out: Path) -> dict:
    """The run's status: "invalid" (an archive, reference or identity mismatch: `invalid.json` or a failed ledger row),
    "capped" (closed by the deadline or the disk cap), "complete", or "incomplete" (still running, or closed early
    without a failure). Only an invalid run is unreadable; a capped run keeps its accepted games (plan 3.1)."""
    out = Path(out)
    rows = ledger_rows(out)
    led = out / "ledger.jsonl"
    base = {"ledger_sha256": hashlib.sha256(led.read_bytes()).hexdigest() if led.exists() else None}
    if (out / "invalid.json").exists() or any(r.get("status") == "fail" for r in rows):
        why = json.loads((out / "invalid.json").read_text()) if (out / "invalid.json").exists() else \
            next(r for r in rows if r.get("status") == "fail")
        return {**base, "status": "invalid", "why": why}
    man = json.loads((out / "manifest.json").read_text()) if (out / "manifest.json").exists() else {}
    closed = man.get("closed")
    if man.get("complete"):
        return {**base, "status": "complete", "closed": closed}
    if closed == "interrupted":                         # amendment A2 item 1: a worker crash; resumable, not invalid
        return {**base, "status": "interrupted", "closed": closed}
    if closed in CAPPED or any(r.get("status") in ("terminated", "late", "disk_cap") for r in rows):
        return {**base, "status": "capped", "closed": closed}
    return {**base, "status": "incomplete", "closed": closed}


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
    "coverage"}}. Refuses (ValueError) an invalid run, a game accepted twice, and any accepted file that is missing or
    not the bytes its record binds (the line, each capture part, the coverage receipt and the line hash it names)."""
    out = Path(out)
    st = run_status(out)
    if st["status"] == "invalid":
        raise ValueError(f"{out}: the pass is invalid ({json.dumps(st['why'])[:300]}); nothing is read")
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
        for part, meta in parts.items():
            _verify_file(base / "capture" / meta["file"], meta["sha256"], f"capture part {part}")
        cov = None
        if line["round32"]["capture"]:               # every capture-on line has a receipt, parts or not (r2 B4)
            c = r.get("coverage") or {}
            cov = json.loads(_verify_file(base / "coverage" / Path(str(c.get("file"))).name, c.get("sha256"),
                                          "coverage receipt"))
            if cov.get("record_sha256") != r["sha256"] or set(cov.get("fields") or {}) != set(COVERAGE_FIELDS) or \
                    [cov.get("copy"), cov.get("deal")] != list(key):
                raise ValueError(f"{out}: game {key}: the coverage receipt is stale (another line, game or field set)")
        elif r.get("coverage") is not None:
            raise ValueError(f"{out}: game {key}: a capture-off line with a coverage receipt")
        games[key] = {"line": line, "ledger": r, "capture_dir": base / "capture", "coverage": cov}
    return games


# ------------------------------------------------------------------------------------------------ the snapshot
# A finalized accepted-run snapshot (code review r2 B1 and B4): the one view of a dispatcher OUT that certification,
# the production receipt, the prefix and the analysis driver read. It is rebuilt from the files every time, never read
# from a summary.
SNAPSHOT_SCHEMA = "round32-accepted-snapshot-v1"
FINAL = ("complete", "capped", "interrupted")   # interrupted: A2 item 1 (production uses its checked prefix
#                                                   only when the caps prevent a resume; certification needs complete)


def _sha_file(f: Path) -> str | None:
    return hashlib.sha256(Path(f).read_bytes()).hexdigest() if Path(f).exists() else None


def _host_lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()] if Path(path).exists() else []


def _same_path(a, b) -> bool:
    return Path(str(a)).expanduser().resolve() == Path(str(b)).expanduser().resolve()


def accepted_snapshot(out: Path, recheck_coverage: bool = False) -> dict:
    """The finalized accepted-run snapshot of a dispatcher OUT. Returns {"doc": the JSON-ready snapshot, "games":
    {cell: accepted_games(out, cell)}} after checking, from the files:
    - the run path: OUT holds `launch.json` (its binding), `manifest.json` (written at exit) and `ledger.jsonl`;
    - the disposition: the run status (`run_status`) is "complete" or "capped" (an invalid or incomplete run refuses);
    - the launches: every run ID that accepted a game, and the manifest's run ID, has a start and a stop row in the
      bound host ledger for this OUT, on one host of the launch platform and at the launch head; no launch on this OUT
      is still open (a start row without its stop);
    - every accepted game re-verified (`accepted_games`: the line, each capture part and the coverage receipt against
      the acceptance ledger row); with `recheck_coverage`, the coverage checks re-run on the accepted parts and their
      result equal to the receipt's.
    `doc` (schema `round32-accepted-snapshot-v1`): {"schema", "out", "mode", "platform", "head", "host",
    "host_ledger", "run_ids", "manifest_run_id", "disposition", "closed", "ledger_sha256", "launch_sha256",
    "cells": {cell: {"copy:deal": {"line_sha256", "parts": {part: sha256}, "coverage_sha256" (None: capture off),
    "coverage": {field: bool pass} (None: capture off), "run_id"}}}, "digest"}; `digest` is the sha256 of the
    canonical doc without it. Production OUTs have one cell, "production" (the census and rest rows together);
    identity OUTs "off" and "on". Raises ValueError when any check fails."""
    out = Path(out).expanduser().resolve()
    files = {n: out / n for n in ("launch.json", "manifest.json", "ledger.jsonl")}
    st = run_status(out)
    if st["status"] == "invalid":
        raise ValueError(f"{out}: the pass is invalid ({json.dumps(st['why'])[:300]}); nothing is read")
    if missing := [n for n, f in files.items() if not f.exists()]:
        raise ValueError(f"{out}: not a finished dispatcher OUT (no {', '.join(missing)})")
    if st["status"] not in FINAL:
        raise ValueError(f"{out}: the run is {st['status']}, not finalized ({' or '.join(FINAL)})")
    bind = json.loads(files["launch.json"].read_text())
    man = json.loads(files["manifest.json"].read_text())
    mode, platform, head = bind.get("mode"), bind.get("platform"), bind.get("head")
    if man.get("mode") != mode or man.get("head") != head or man.get("platform") != platform:
        raise ValueError(f"{out}: the manifest's mode, head or platform is not the launch binding's")
    cells = {"production": "block"} if mode == "production" else {"off": "off", "on": "on"}
    games = {c: accepted_games(out, cell) for c, cell in cells.items()}
    led = Path(str(bind.get("host_ledger") or "")).expanduser()
    lines = [x for x in _host_lines(led) if x.get("out") and _same_path(x["out"], out)]
    starts = {x.get("run_id"): x for x in lines if x.get("event") == "start"}
    stops = {x.get("run_id"): x for x in lines if x.get("event") == "stop"}
    if still := sorted(set(starts) - set(stops)):
        raise ValueError(f"{out}: launch {still[0]} has no stop row in {led}: the run is not finalized")
    run_ids = sorted({g["ledger"].get("run_id") for c in games.values() for g in c.values()} |
                     {man.get("run_id")}, key=str)
    hosts = set()
    for rid in run_ids:
        a, b = starts.get(rid), stops.get(rid)
        if a is None or b is None:
            raise ValueError(f"{out}: launch {rid!r} has no start and stop rows for this OUT in {led}")
        if a.get("head") != head or a.get("host") != b.get("host") or \
                not str(a.get("host", "")).startswith(f"{platform}:"):
            raise ValueError(f"{out}: launch {rid} ran on {a.get('host')} at {a.get('head')}, not {platform} at {head}")
        hosts.add(a["host"])
    if len(hosts) != 1:
        raise ValueError(f"{out}: the launches ran on more than one host: {sorted(hosts)}")
    doc_cells: dict = {}
    for c, acc in games.items():
        doc_cells[c] = {}
        for key, g in sorted(acc.items()):
            r, cov = g["ledger"], g["coverage"]
            if recheck_coverage and cov is not None:
                try:
                    again = coverage_failures(key, g["line"], load_capture(g["line"], g["capture_dir"]))
                except CaptureUnreadable as e:
                    again = {f: [str(e)] for f in COVERAGE_FIELDS}
                if canonical(again) != canonical(cov["fields"]):
                    raise ValueError(f"{out}: game {key}: coverage re-run on the accepted parts is not its receipt's")
            doc_cells[c][f"{key[0]}:{key[1]}"] = {
                "line_sha256": r["sha256"], "parts": {p: m["sha256"] for p, m in (r.get("parts") or {}).items()},
                "coverage_sha256": None if cov is None else r["coverage"]["sha256"],
                "coverage": None if cov is None else {f: not v for f, v in cov["fields"].items()},
                "run_id": r.get("run_id")}
    doc = {"schema": SNAPSHOT_SCHEMA, "out": str(out), "mode": mode, "platform": platform, "head": head,
           "host": hosts.pop(), "host_ledger": str(led), "run_ids": run_ids, "manifest_run_id": man.get("run_id"),
           "disposition": st["status"], "closed": st.get("closed"), "ledger_sha256": st["ledger_sha256"],
           "launch_sha256": _sha_file(files["launch.json"]), "cells": doc_cells}
    doc["digest"] = hashlib.sha256(canonical(doc).encode()).hexdigest()
    return {"doc": doc, "games": games}


def verify_snapshot(doc: dict) -> list[str]:
    """A saved snapshot doc against its OUT now: the snapshot rebuilt from the files must be the same (its digest).
    Empty when it still holds."""
    try:
        again = accepted_snapshot(Path(doc["out"]))["doc"]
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
    the snapshot refuses (invalid, incomplete, or not production)."""
    snap = snapshot or accepted_snapshot(out)
    doc = snap["doc"]
    if doc["mode"] != "production":
        raise ValueError(f"{doc['out']}: a prefix is computed for a production run only, not {doc['mode']}")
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
