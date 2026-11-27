"""Round 34 checker (round34/prereg.md v4 sections 4, 5 and 13 item 4; build unit 1): the list builder and the smoke
comparator for the parent replays.

**Lists (section 4).** Generated from the rules, never copied by hand, in `round31_list_text` form ("<agent> <deal>\n"),
copy-major (copy 1's games, then 2, then 3, each in the stage's deal order), so a driver groups them per agent in order:
- pilot: 980000-980999 ordered by ascending sha256("round34-fixed-p1-v1:<deal>") hex, ranks 0-299, candidate copies.
- smoke: per copy k, scanning ranks 300-999 in hash order, the first 2 deals whose `pairs.csv` row is `played_eligible`
  with `exposed` 1, then the first 2 `control_fill` deals with world blinds >= 9 (facts 10); parent and candidate lists.
- fresh: 927000-928499 ascending, candidate and parent lists. panel: 100000-100299 ascending, candidate copies.
The builder checks the free checks (pilot deal-list sha256, first ten, 31 parent wins, facts 10's smoke list) and
`rust_scripted_shop.ROUND34_LIST_SHA256` pins the files. The smoke reference table (`lists/smoke_reference.tsv`, pinned
here) binds each smoke copy-deal to its Round 29 checkpoint file and that file's sha256: the LHF treatment out for a
played game, the LH control out for a fill (section 5).

**Smoke comparator (section 5), parent replays.** Per copy-deal:
- archived side: the bound file's sha256 (and the archive's own `.sha256` list), one line for the deal, its thresholds,
  its identity (treatment: Round 27's LH2RR78AOa4 gameplay identity plus the `lhf` block; control: without it; the frozen
  obs v2 digest; the Mac wheel; copy k's model pin) and its blinds and won against the `world_*` columns;
- live identity on its own: the full LHF2RR78AOa4 gameplay identity with the obs v2 digest by the `closed_round_digest`
  rule (live digest 7d6e2895 or c700a58e with `native/` equal to 7db4fe359), copy k's model pin, obs v2, the thresholds,
  this host's wheel in `shop22_check.PLATFORM_ENGINES`; for a fill, the archived control's gameplay identity equal to
  the live one without its `lhf` block, and the live `lhf` block equal to the route pin;
- play: `round31_check.end_to_end_failures` with the fill flag (timing keys dropped; hand-event steps kept and exact;
  zero LHF activity on fills), the hand-event step rule, the AO stream and the terminal record. Unlike Round 32's
  `archive_failures` there is no per-step trace or post-reset hash (Round 34 records neither) and no old-digest pin.
A failing replay reports its first differing stream, key and step, and whether it differs in play or only identity.

Usage:
  python scripts/round34_check.py lists [--write]          # build every list and the smoke table; free checks
  python scripts/round34_check.py smoke OUT [--list smoke_parent] [--json FILE]
  python scripts/round34_check.py dev-replay OUT [--list smoke_parent] [--workers N]   # build check only, not evidence
  python scripts/round34_check.py receipt OUT [--other-smoke OUT2]      # certify, read out, write receipts/<key>.json
  python scripts/round34_check.py export-pairs OUT                      # pilot, fresh: data/round34_p_lhf/
  python scripts/round34_check.py export-panel OUT --entry TEXT         # the certified panel through record_results

**Stage outputs (build units 2-4).** `scan_output` streams a stage's checkpoint lines once: every listed game exactly
once, each valid (`game_failures`: its own identity, no masked action, one game_end with no dead end or truncation).
`pilot_gate` (K-O on integer sums, spread stop compared as variances), `fresh_verdict` (V-B through
round28_check.interval, the win guard on the integer win sum) and `secondary` (section 9) read per-game summaries.
`write_receipt` certifies OUT (round34_run.certify) and writes the `round34-receipt-v1` receipt the next stage's
manifest binds; every export first runs `stage_evidence` (certified, bound by its receipt, every game valid).
"""
from __future__ import annotations

import argparse
import collections
import copy
import csv
import gzip
import hashlib
import io
import json
import math
import os
import platform
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import raw_files as rf  # noqa: E402
import round29_check as r29  # noqa: E402
import round31_check as r31  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

ARM = "LHF2RR78AOa4"
CTRL = r29.CTRL
COPIES = (1, 2, 3)
ARCHIVE = Path("~/personal_projects/balatro_rl/archive/round29/out").expanduser()
LIST_DIR = ROOT.joinpath(*rss.ROUND34_LIST_DIR)
PAIRS = ROOT / "data" / "round29_lhf_980000" / "pairs.csv"
PAIRS_SHA256 = "3dd18b896bdea2e4253a5b5f4c574381485676934ff31686971e89f23af732a2"
PILOT_SALT = "round34-fixed-p1-v1"
PILOT_RANKS, SMOKE_RANKS = range(0, 300), range(300, 1000)
PILOT_DEALS_SHA256 = "5135aaba219c74d8badf19cc82843bcd39456bc53a8496446306acf74bb5514d"   # facts 3
PILOT_FIRST_TEN = (980587, 980334, 980050, 980252, 980405, 980168, 980304, 980384, 980125, 980742)
PILOT_PARENT_WINS = 31
SMOKE_KEYS = ((1, 980562), (1, 980426), (1, 980258), (1, 980631), (2, 980055), (2, 980426), (2, 980258), (2, 980562),
              (3, 980562), (3, 980426), (3, 980528), (3, 980055))                       # facts 10, with the filter
SMOKE_TABLE = LIST_DIR / "smoke_reference.tsv"
SMOKE_TABLE_SHA256 = "9ea428d13cb365e1e72d7b7f2b057b33709574b4b79ad82f1699c204cfa6c5f4"
SMOKE_COLUMNS = ("copy", "deal", "agent", "source", "fill", "hash_rank", "world_blinds", "world_won", "archive_file",
                 "archive_sha256")
MODEL_PINS = {   # facts 1.3: (final.zip sha256, manifest.json sha256)
    "shop26c2p1_s1+ov2": ("501157b2bb9cd9d7a39f6e3519faeff519a23a6a027faecdb769f6e664238ced",
                          "7447b09d53c82048e7cf1ed1a8f159b2b0913ed2f1c98343052d6a0d4bc0276a"),
    "shop26c2p1_s2+ov2": ("b7634714a2bd845c2ca73f20349fc8afd88a7078b74993f1e76143a45e94654e",
                          "3ffc29888e0f2eba983285e002233edc1ff1b36abf00025fa2e5073afad991a5"),
    "shop26c2p1_s3+ov2": ("ff72003af1cc6a644bc1bb994b9bc76f9e51228d8f044ec60ff1e2ea1d47ae7b",
                          "ef65425b73c737c2fdb72a53fb931d6d0078e1d6faad4d082694890564707784"),
    "shop13c_s1+ov2": ("164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20",
                       "7a0bd584f514dd1013d6740980c05b53d8f3ee36a0bfbf1adff5f89592696a99"),
    "shop13c_s2+ov2": ("e0a25f7e0112ce558d0700d635a9a056391ad1c06aceb923a2cbbd2e1e174d02",
                       "0ff1333ae96609da1b5203723e56216ec3fc6f33f4bcabec555edadc16b5ea9a"),
    "shop13c_s3+ov2": ("68de30e4347998cc0929ccb4fe9cd1202d3e400f49612e49aae8fd640087e7ce",
                       "83a6cc52f9c22e53358085222c1b4917b4cf51af579deddaa4f73772689a61d6")}
# The one approved obs v2 digest transition (tests/closed_round_digest.py, ported to a script per prereg section 5).
FROZEN_V2 = "7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357"   # Round 29 e6de6fa0b
STAGEC_V2 = "c700a58e56d1d9420650a4a437edf54a75a7f05ab9ba25c00f47b800b051a342"   # shop26 Stage C 7db4fe359
STAGEC_NATIVE_COMMIT = "7db4fe359"
canonical = r29.canonical


def agent(kind: str, k: int) -> str:
    return rss.ROUND34_AGENTS[kind].format(k)


def copy_of(name: str) -> int:
    """The lineage k of a Round 34 agent name."""
    for kind in rss.ROUND34_AGENTS:
        for k in COPIES:
            if name == agent(kind, k):
                return k
    raise SystemExit(f"{name}: not a Round 34 copy")


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ------------------------------------------------------------------------------------------------ the list builder
def hash_order() -> list[int]:
    """980000-980999 by ascending sha256("round34-fixed-p1-v1:<deal>") hex digest (facts 3)."""
    return sorted(range(980000, 981000), key=lambda d: sha256(f"{PILOT_SALT}:{d}".encode()))


def pairs() -> dict[tuple[int, int], dict]:
    """`data/round29_lhf_980000/pairs.csv` rows keyed (copy, deal), refused unless the file hashes to its pin."""
    raw = rf.read_bytes(PAIRS)
    if sha256(raw) != PAIRS_SHA256:
        raise SystemExit(f"{PAIRS}: sha256 {sha256(raw)} is not the pinned {PAIRS_SHA256}")
    return {(int(r["copy"]), int(r["deal"])): r for r in csv.DictReader(io.StringIO(raw.decode()))}


def smoke_keys(order: list[int], rows: dict) -> list[tuple[int, int]]:
    """Facts 10's rule: per copy, the first 2 exposed played-LHF deals, then the first 2 fills with world blinds >= 9,
    scanning hash ranks 300-999."""
    out = []
    for k in COPIES:
        scan = [rows[(k, d)] for d in (order[i] for i in SMOKE_RANKS)]
        played = [int(r["deal"]) for r in scan if r["source"] == "played_eligible" and r["exposed"] == "1"][:2]
        fills = [int(r["deal"]) for r in scan if r["source"] == "control_fill" and int(r["world_blinds"]) >= 9][:2]
        out += [(k, d) for d in played + fills]
    return out


def build_lists() -> dict[str, str]:
    """Every Round 34 list's text, name -> `round31_list_text`, after the free checks."""
    order, rows = hash_order(), pairs()
    pilot = [order[i] for i in PILOT_RANKS]
    bad = []
    if sha256("".join(f"{d}\n" for d in pilot).encode()) != PILOT_DEALS_SHA256:
        bad.append("pilot deal list does not hash to facts 3's 5135aaba...")
    if tuple(pilot[:10]) != PILOT_FIRST_TEN:
        bad.append(f"pilot first ten {pilot[:10]} are not facts 3's")
    wins = sum(int(rows[(k, d)]["world_won"]) for k in COPIES for d in pilot)
    if wins != PILOT_PARENT_WINS:
        bad.append(f"pilot parent world has {wins} wins, not {PILOT_PARENT_WINS}")
    smoke = smoke_keys(order, rows)
    if tuple(smoke) != SMOKE_KEYS:
        bad.append(f"smoke copy-deals {smoke} are not facts 10's")
    if set(d for _, d in smoke) & set(pilot):
        bad.append("a smoke deal is a pilot deal")
    if bad:
        raise SystemExit("Round 34 list builder: " + "; ".join(bad))
    fresh = range(rss.ROUND34_RESERVED[0], rss.ROUND34_RESERVED[1] + 1)
    panel = range(100000, 100300)
    per = lambda kind, deals: [(agent(kind, k), d) for k in COPIES for d in deals]   # noqa: E731
    return {"smoke_parent": rss.round31_list_text((agent("parent", k), d) for k, d in smoke),
            "smoke_candidate": rss.round31_list_text((agent("candidate", k), d) for k, d in smoke),
            "pilot": rss.round31_list_text(per("candidate", pilot)),
            "fresh_candidate": rss.round31_list_text(per("candidate", fresh)),
            "fresh_parent": rss.round31_list_text(per("parent", fresh)),
            "panel": rss.round31_list_text(per("candidate", panel))}


def archive_lines(path: Path) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {}
    for line in gzip.decompress(path.read_bytes()).decode().splitlines():
        if line.strip():
            g = json.loads(line)
            out.setdefault(int(g["row"]["seed"]), []).append(g)
    return out


def build_smoke_table(archive: Path = ARCHIVE) -> str:
    """The smoke reference table's TSV text: each smoke copy-deal bound to the one Round 29 checkpoint file holding
    its world game (treatment out for a played game, control out for a fill), cross-checked against the archive's
    `.sha256` list and the pairs.csv outcomes."""
    rows, order = pairs(), hash_order()
    out = ["\t".join(SMOKE_COLUMNS)]
    for k, d in SMOKE_KEYS:
        r = rows[(k, d)]
        fill = r["source"] == "control_fill"
        side, arm = ("control", CTRL) if fill else ("treatment", ARM)
        folder = f"B{int(r['chunk']):02d}_{side}"
        listed = dict(reversed(ln.split("  ")) for ln in (archive / f"{folder}.sha256").read_text().splitlines()
                      if ln.strip())
        hits = []
        for f in sorted((archive / folder / "ckpt").glob(f"{agent('parent', k)}_{arm}_part*.jsonl.gz")):
            games = archive_lines(f)
            if d in games:
                hits.append((f, len(games[d])))
        if len(hits) != 1 or hits[0][1] != 1:
            raise SystemExit(f"copy {k} deal {d}: {len(hits)} files in {folder} hold it (one line in one file needed)")
        f = hits[0][0]
        got = sha256(f.read_bytes())
        if listed.get(f"./ckpt/{f.name}") != got:
            raise SystemExit(f"{f}: sha256 {got} is not the archive list's {listed.get(f'./ckpt/{f.name}')}")
        g = archive_lines(f)[d][0]
        if (g["row"].get("blinds"), g["row"].get("won")) != (int(r["world_blinds"]), int(r["world_won"])):
            raise SystemExit(f"{f} deal {d}: blinds/won are not pairs.csv's world outcome")
        out.append("\t".join(str(x) for x in (k, d, agent("parent", k), r["source"], int(fill), order.index(d),
                                              r["world_blinds"], r["world_won"], f"{folder}/ckpt/{f.name}", got)))
    return "\n".join(out) + "\n"


def smoke_table() -> dict[tuple[int, int], dict]:
    """The committed smoke reference table, refused unless its bytes hash to the pin."""
    raw = SMOKE_TABLE.read_bytes()
    if sha256(raw) != SMOKE_TABLE_SHA256:
        raise SystemExit(f"{SMOKE_TABLE}: sha256 {sha256(raw)} is not the pinned {SMOKE_TABLE_SHA256}")
    return {(int(r["copy"]), int(r["deal"])): r for r in csv.DictReader(io.StringIO(raw.decode()), delimiter="\t")}


# ------------------------------------------------------------------------------------------------ pins
def native_is_stage_c() -> bool:
    """The working tree's native/ equals Stage C's native commit exactly."""
    return subprocess.run(["git", "diff", "--quiet", STAGEC_NATIVE_COMMIT, "--", "native/"], cwd=ROOT).returncode == 0


def approved_v2() -> str:
    """The live obs v2 digest, refused unless it is the frozen value, or Stage C's with native/ at Stage C's commit."""
    import public_view as pv
    d = pv.digest()
    if not (d == FROZEN_V2 or (d == STAGEC_V2 and native_is_stage_c())):
        raise SystemExit(f"obs v2 digest {d[:16]} is neither the closed rounds' {FROZEN_V2[:8]} nor Stage C's "
                         f"{STAGEC_V2[:8]} at {STAGEC_NATIVE_COMMIT}")
    return d


def with_digest(ident: dict, digest: str) -> dict:
    out = copy.deepcopy(ident)
    out["obs"]["v2_digest"] = digest
    return out


def host_platform() -> str:
    return {"Linux": "linux", "Darwin": "mac"}[platform.system()]


def model_failures(name: str) -> list[str]:
    """The agent's final.zip and the training manifest beside it hash to facts 1.3's pins."""
    import rust_shop_panel as rsp
    model = ROOT / rsp.agent_row(name)[0]
    bad = []
    for f, want in zip((model, model.parent / "manifest.json"), MODEL_PINS[name]):
        if not f.exists():
            bad.append(f"{name}: {f} missing")
        elif sha256(f.read_bytes()) != want:
            bad.append(f"{name}: {f.name} sha256 is not the pin {want[:16]}")
    return bad


def want_gameplay(k: int, arm: str) -> dict:
    """The gameplay identity pinned for copy k: Round 27's recorded LH2RR78AOa4 one, plus the `lhf` block for ARM."""
    return r29.want_identity(k, arm)


def archived_failures(lab: str, k: int, d: int, ref: dict, row: dict, fill: bool) -> list[str]:
    """The archived world game against its pins: thresholds, deal, gameplay identity (frozen digest), Mac wheel, copy
    k's model pin, and its blinds and won against the table's pairs.csv outcome."""
    got = ref.get("identity") or {}
    want = want_gameplay(k, CTRL if fill else ARM)
    bad = []
    if int(ref["row"]["seed"]) != d:
        bad.append(f"{lab}: archived line is deal {ref['row']['seed']}")
    if canonical(ref.get("thresholds")) != canonical(r29.r28.recorded_identity(k).get("thresholds")):
        bad.append(f"{lab}: archived thresholds {ref.get('thresholds')} are not Round 27's")
    if (got.get("obs") or {}).get("v2_digest") != FROZEN_V2:
        bad.append(f"{lab}: archived obs v2 digest is not the frozen {FROZEN_V2[:8]}")
    if canonical(r29.gameplay(got)) != canonical(want):
        bad.append(f"{lab}: archived identity differs from its pins in {r29.sc.differing_keys(r29.gameplay(got), want)}")
    if got.get("model_sha256") != MODEL_PINS[agent("parent", k)][0]:
        bad.append(f"{lab}: archived model sha256 is not copy {k}'s pin")
    if canonical(got.get("engine")) != canonical(r29.PLATFORM_ENGINES["mac"]):
        bad.append(f"{lab}: archived engine {got.get('engine')} is not Round 29's Mac wheel")
    if (ref["row"].get("blinds"), ref["row"].get("won")) != (int(row["world_blinds"]), int(row["world_won"])):
        bad.append(f"{lab}: archived blinds/won are not the pinned world outcome")
    return bad


def identity_failures(lab: str, name: str, rep: dict, digest: str, host: str | None = None) -> list[str]:
    """A live game of copy `name` (parent or candidate) on its own against its full LHF2RR78AOa4 identity: the
    gameplay identity pinned for its lineage with its own model pin, the approved obs v2 digest, obs v2, Round 27's
    thresholds and the wheel of `host` (default this host) in `PLATFORM_ENGINES`."""
    k = copy_of(name)
    got = rep.get("identity") or {}
    want = {**with_digest(want_gameplay(k, ARM), digest), "model_sha256": MODEL_PINS[name][0]}
    bad = []
    if (got.get("obs") or {}).get("v2_digest") != digest:
        bad.append(f"{lab}: live obs v2 digest {str((got.get('obs') or {}).get('v2_digest'))[:16]} is not the "
                   f"approved {digest[:16]}")
    if canonical(r29.gameplay(got)) != canonical(want):
        bad.append(f"{lab}: live identity differs from the {ARM} pins in {r29.sc.differing_keys(r29.gameplay(got), want)}")
    if (got.get("flags") or {}).get("obs_version") != "v2":       # greedy: run_job plays reevaluate's greedy row only
        bad.append(f"{lab}: live game is not obs v2")
    if got.get("model_sha256") != MODEL_PINS[name][0]:
        bad.append(f"{lab}: live model sha256 is not {name}'s pin")
    host = host or host_platform()
    if canonical(got.get("engine")) != canonical(r29.PLATFORM_ENGINES[host]):
        bad.append(f"{lab}: live engine {got.get('engine')} is not the {host} wheel")
    if canonical(rep.get("thresholds")) != canonical(r29.r28.recorded_identity(k).get("thresholds")):
        bad.append(f"{lab}: live thresholds {rep.get('thresholds')} are not Round 27's")
    return bad


def live_identity_failures(lab: str, k: int, rep: dict, ref: dict, fill: bool, digest: str,
                           host: str | None = None) -> list[str]:
    """A parent replay on its own against its full LHF2RR78AOa4 identity (`identity_failures`); for a fill also against
    the archived control's common gameplay configuration and the `lhf` route pin."""
    import lhf_rule as L
    got = rep.get("identity") or {}
    bad = identity_failures(lab, agent("parent", k), rep, digest, host)
    if fill:
        common = {kk: v for kk, v in r29.gameplay(got).items() if kk != "lhf"}
        ctrl = with_digest(r29.gameplay(ref.get("identity") or {}), digest)
        if canonical(common) != canonical(ctrl):
            bad.append(f"{lab}: live gameplay identity without lhf differs from the archived control's in "
                       f"{r29.sc.differing_keys(common, ctrl)}")
        if canonical(got.get("lhf")) != canonical(L.config(*rss.ARMS[ARM]["lh_var"][:2])):
            bad.append(f"{lab}: live lhf block is not the route pin")
    return bad


# ------------------------------------------------------------------------------------------------ the comparator
def play_failures(lab: str, ref: dict, rep: dict, fill: bool) -> list[str]:
    """Rows and streams (Round 31's end-to-end comparator, timing dropped, hand-event steps kept), the hand-event step
    rule, the AO stream and the terminal record."""
    return (r31.end_to_end_failures(lab, ref, rep, fill) + r29.hand_step_failures(lab, rep) + r31.ao_failures(lab, rep)
            + r31.termination_failures(lab, rep))


def _step_of(x) -> int | None:
    if isinstance(x, dict):
        for key in ("step", "entry_step", "end_step"):
            if r29.is_int(x.get(key)):
                return x[key]
    return None


#: the per-game rules play_failures applies beside the stream comparison, and the stream each one reads
RULE_STREAMS = (("hand_events", r29.hand_step_failures), ("ao_log", r31.ao_failures),
                ("game_end", r31.termination_failures))


def first_difference(ref: dict, rep: dict, fill: bool, failures=()) -> dict | None:
    """The earliest difference the end-to-end comparator sees, on the same normalised sides: per stream (the declared
    ones and `lhf_exec`) the first differing row (its index, differing keys and step), a stream present on one side
    only compared as empty on the other (an empty one named missing; a control fill's empty `lhf_exec` is no
    difference), then the row (in a fill, any nonzero LHF summary on either side), and the one with the smallest step
    (a row difference or a missing stream, which have no step, last). With no stream or row difference but play
    `failures`, the first failure is named with the stream of the rule that gave it (hand-event steps, AO, terminal
    record)."""
    a, b = r31.strip_ld(ref), r31.strip_ld(rep)
    flags = (a.get("identity") or {}).get("flags") or {}
    streams = (*r29.r28.declared_streams(CTRL, flags), "lhf_exec")
    found = []
    if fill:
        if lhf := sorted({k for g in (a, b) for k in r29.LHF_FIELDS if g["row"].get(k, 0) != 0}):
            found.append({"stream": "row", "index": None, "keys": lhf, "step": None,
                          "archived": {k: a["row"].get(k) for k in lhf}, "replay": {k: b["row"].get(k) for k in lhf}})
        a, b = ({**g, "row": {kk: v for kk, v in g["row"].items() if kk not in r29.LHF_FIELDS}} for g in (a, b))
    for s in streams:
        if (s in a) != (s in b) and not (a.get(s) or b.get(s)):
            if not (fill and s == "lhf_exec"):
                found.append({"stream": s, "index": None, "keys": [f"<stream missing on the "
                              f"{'replay' if s in a else 'archived'} side>"], "step": None, "archived": None,
                              "replay": None})
            continue
        xs, ys = r29.strip_timing(a.get(s) or []), r29.strip_timing(b.get(s) or [])
        if canonical(xs) == canonical(ys):
            continue
        i = r29._first_diff(xs, ys)  # noqa: SLF001
        x = xs[i] if i < len(xs) else None
        y = ys[i] if i < len(ys) else None
        keys = (r29.sc.differing_keys(x, y) if isinstance(x, dict) and isinstance(y, dict)
                else ["<row present on one side only>"])
        step = _step_of(x) if _step_of(x) is not None else _step_of(y)
        found.append({"stream": s, "index": i, "keys": keys, "step": step, "archived": x, "replay": y})
    ra, rb = r29.strip_timing(a["row"]), r29.strip_timing(b["row"])
    if canonical(ra) != canonical(rb):
        found.append({"stream": "row", "index": None, "keys": r29.sc.differing_keys(ra, rb), "step": None,
                      "archived": {kk: ra.get(kk) for kk in r29.sc.differing_keys(ra, rb)},
                      "replay": {kk: rb.get(kk) for kk in r29.sc.differing_keys(ra, rb)}})
    if found:
        return min(found, key=lambda f: (f["step"] is None, f["step"] or 0))
    if not failures:
        return None
    lab = str(failures[0]).split(": ", 1)[0]
    stream = next((s for s, rule in RULE_STREAMS if failures[0] in rule(lab, rep)), "<no stream or row difference>")
    return {"stream": stream, "index": None, "keys": [failures[0]], "step": None, "archived": None, "replay": None}


def reference(key: tuple[int, int], row: dict, archive: Path = ARCHIVE) -> dict:
    """The world game of one smoke copy-deal from its bound checkpoint file (sha256 checked first)."""
    f = Path(archive) / row["archive_file"]
    raw = f.read_bytes()
    if sha256(raw) != row["archive_sha256"]:
        raise SystemExit(f"{f}: sha256 {sha256(raw)} is not the bound {row['archive_sha256']}")
    games = archive_lines(f)
    if len(games.get(key[1], [])) != 1:
        raise SystemExit(f"{f}: deal {key[1]} is not one line in the bound file")
    return games[key[1]][0]


def compare_one(key: tuple[int, int], row: dict, ref: dict, rep: dict | None, digest: str,
                host: str | None = None) -> dict:
    """One parent replay against its archived world game: {"key", "fill", "result": pass / identity / play / missing,
    "identity", "play", "first"}."""
    lab = f"copy {key[0]} deal {key[1]}"
    fill = row["fill"] == "1"
    out = {"key": list(key), "fill": fill, "identity": archived_failures(lab, key[0], key[1], ref, row, fill),
           "play": [], "first": None}
    if rep is None:
        return {**out, "result": "missing", "play": [f"{lab}: no replay record"]}
    out["identity"] += live_identity_failures(lab, key[0], rep, ref, fill, digest, host)
    out["play"] = play_failures(lab, ref, rep, fill)
    if out["play"]:
        out["first"] = first_difference(ref, rep, fill, out["play"])
    elif out["identity"]:                                # the failing identity check names its field
        out["first"] = {"stream": "identity", "index": None, "keys": out["identity"], "step": None, "archived": None,
                        "replay": None}
    out["result"] = "play" if out["play"] else "identity" if out["identity"] else "pass"
    return out


ALL_AGENTS = tuple(agent(kind, k) for kind in ("parent", "candidate") for k in COPIES)


def ckpt_lines(out: Path):
    """(agent, game line text, its byte length) for every line under OUT/ckpt, each checkpoint read once (.jsonl or
    finalize_panel's .jsonl.gz); the agent comes from the file name `<agent>_<arm>[<tag>].jsonl`. SystemExit on a file
    of no Round 34 copy or arm."""
    d = Path(out) / "ckpt"
    for name in sorted({f.name.split(".jsonl")[0] for f in d.glob("*.jsonl*")}) if d.is_dir() else []:
        if (d / f"{name}.jsonl").exists() and (d / f"{name}.jsonl.gz").exists():
            raise SystemExit(f"{d / name}: .jsonl and .jsonl.gz twins; one checkpoint has two copies")
        who = [a for a in ALL_AGENTS if name == f"{a}_{ARM}" or name.startswith(f"{a}_{ARM}_")]
        if len(who) != 1:
            raise SystemExit(f"{d / name}: not a checkpoint of a Round 34 copy playing {ARM}")
        with rf.open_text(d / f"{name}.jsonl") as fh:
            for line in fh:
                if line.strip():
                    yield who[0], line, len(line.encode())


def replay_games(out: Path, name: str) -> dict[tuple[str, int], dict]:
    """The lines of a list's games under OUT/ckpt, whatever the chunk tags (unit 1's one-file-per-game dev replay or
    the driver's `_part<c>of<k>` chunks); SystemExit on a game held twice."""
    want = rss.round34_list(name)
    games: dict[tuple[str, int], dict] = {}
    for a, line, _ in ckpt_lines(out):
        g = json.loads(line)
        if type(g["row"]["seed"]) is not int:
            raise SystemExit(f"{out}: {a} deal {g['row']['seed']!r} is not an integer")
        key = (a, g["row"]["seed"])
        if key in want:
            if key in games:
                raise SystemExit(f"{out}: {key} is held twice under ckpt/")
            games[key] = g
    return games


def smoke_report(out: Path, name: str = "smoke_parent", archive: Path = ARCHIVE, host: str | None = None) -> dict:
    """The parent replays against their archived world games (section 5). `host`: the launch host whose wheel the
    live identity must carry (default this host)."""
    if name != "smoke_parent":
        raise SystemExit("the comparator compares the parent replays only")
    table, digest = smoke_table(), approved_v2()
    games = replay_games(out, name)
    results = []
    for k, d in SMOKE_KEYS:
        row = table[(k, d)]
        results.append(compare_one((k, d), row, reference((k, d), row, archive), games.get((agent("parent", k), d)),
                                   digest, host))
    return {"list": name, "list_sha256": rss.ROUND34_LIST_SHA256[name], "table_sha256": SMOKE_TABLE_SHA256,
            "live_digest": digest, "host": host or host_platform(), "pass": all(r["result"] == "pass" for r in results),
            "results": results}


# ------------------------------------------------------------------------------------------------ stage outputs
#: per-game fields a stage readout keeps (the rest of a 150-180 KB line is read once and dropped)
ACTIVITY = ("lh_changed", "lhf_decisions", "rr_swaps", "rr_rerolls", "ao_changing_firings")
BOSS_ANTES = (4, 5, 6, 7, 8)


def game_failures(lab: str, name: str, g: dict, digest: str, host: str | None = None) -> list[str]:
    """Validity of one live game (sections 5, 6.3, 7, 13): its own identity (`identity_failures`), no masked action,
    and one game_end record agreeing with the run row with no dead end and no truncation
    (`round31_check.termination_failures`)."""
    try:
        bad = identity_failures(lab, name, g, digest, host)
        if g["row"].get("masked_taken") != 0:
            bad.append(f"{lab}: masked actions taken {g['row'].get('masked_taken')!r}")
        return bad + r31.termination_failures(lab, g)
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        return [f"{lab}: malformed game, a field the checks read is missing or wrong ({e!r})"]


def summary(g: dict, nbytes: int) -> dict:
    """The per-game fields the readouts use: outcome, where the game ended (its last blind row), scripted-rule
    activity, the checkpoint line's `seconds` and bytes."""
    r, last = g["row"], (g.get("blinds") or [{}])[-1]

    def exact(x):
        if not r29.is_int(x):
            raise ValueError(f"{x!r} is not an integer")
        return x
    return {"blinds": exact(r["blinds"]), "won": exact(r["won"]), "end_ante": last.get("ante"),
            "end_slot": last.get("slot"), **{f: exact(r.get(f) or 0) for f in ACTIVITY}, "seconds": g.get("seconds"),
            "bytes": nbytes}


def scan_output(out: Path, lists: dict[str, list[int]], host: str, keep=frozenset()) -> dict:
    """Every game under OUT/ckpt against the stage's lists: each listed (agent, deal) exactly once (a missing, doubled or
    unlisted game is a failure), each one valid (`game_failures`) on the launch `host`. Streams the lines once:
    {"games": {(agent, deal): summary}, "full": {key: game} for keys in `keep`, "failures": [...]}."""
    digest = approved_v2()
    want = {(a, int(d)) for a, ds in lists.items() for d in ds}
    if len(want) != sum(len(v) for v in lists.values()):
        raise SystemExit("the stage lists hold a game twice")
    games, full, bad = {}, {}, []
    for a, line, n in ckpt_lines(out):
        try:
            g = json.loads(line)
            key = (a, g["row"]["seed"])
        except (ValueError, KeyError, TypeError) as e:
            bad.append(f"{a}: an unreadable checkpoint line ({e!r})")
            continue
        if type(key[1]) is not int:
            bad.append(f"{a} deal {key[1]!r}: the deal is not an integer")
            continue
        lab = f"{a} deal {key[1]}"
        if key in games:
            bad.append(f"{lab}: played twice")
            continue
        if key not in want:
            bad.append(f"{lab}: not on the stage's lists")
            continue
        bad += game_failures(lab, a, g, digest, host)
        try:
            games[key] = summary(g, n)
        except (KeyError, TypeError, ValueError) as e:
            bad.append(f"{lab}: malformed game ({e!r})")
        if key in keep:
            full[key] = g
    if missing := sorted(want - set(games)):
        bad.append(f"{len(missing)} listed games missing, first {missing[:3]}")
    return {"games": games, "full": full, "failures": bad}


def world_outcomes(keys) -> dict[tuple[int, int], dict]:
    """The pinned pairs.csv `world_*` outcome of each (copy, deal): Round 29's LHF2RR78AOa4 parent game."""
    rows = pairs()
    return {(k, d): {"blinds": int(rows[(k, d)]["world_blinds"]), "won": int(rows[(k, d)]["world_won"]),
                     "end_ante": int(rows[(k, d)]["world_end_ante"]), "end_slot": rows[(k, d)]["world_end_slot"]}
            for k, d in keys}


def by_copy(games: dict, kind: str) -> dict[tuple[int, int], dict]:
    """{(copy, deal): summary} of one arm's games ({(agent, deal): summary})."""
    return {(copy_of(a), d): s for (a, d), s in games.items() if a == agent(kind, copy_of(a))}


def _var(xs: list[Fraction]) -> Fraction:
    m = sum(xs, Fraction(0)) / len(xs)
    return sum(((x - m) ** 2 for x in xs), Fraction(0)) / (len(xs) - 1)


PILOT_S_MIN, PILOT_N_MIN = 90, 0
SPREAD_STOP = Fraction("3.46")
PASS, KILL, SPREAD, UNRESOLVED = "PASS", "KILL", "SPREAD_STOP", "UNRESOLVED"
HELPS, HURTS = "HELPS", "HURTS"


def pilot_gate(cand: dict, world: dict) -> dict:
    """Section 6 on the 900 copy-deals: b(k,d) = candidate blinds - world blinds, w(k,d) the same for won; S and N their
    integer sums; the spreads are the sample SDs over the deals of the copy means. PASS iff S >= 90 and N >= 0 and the
    blinds spread is at most 3.46 (compared as variances, exactly); KILL first, then SPREAD_STOP. The caller makes a
    missing or invalid game UNRESOLVED before this runs."""
    if sorted(cand) != sorted(world):
        raise SystemExit("the pilot gate needs the candidate and world games of the same copy-deals")
    deals = sorted({d for _, d in world})
    copies = sorted({k for k, _ in world})
    b = {key: cand[key]["blinds"] - world[key]["blinds"] for key in world}
    w = {key: cand[key]["won"] - world[key]["won"] for key in world}
    S, N = sum(b.values()), sum(w.values())
    mb = [Fraction(sum(b[(k, d)] for k in copies), len(copies)) for d in deals]
    mw = [Fraction(sum(w[(k, d)] for k in copies), len(copies)) for d in deals]
    vb, vw = _var(mb), _var(mw)
    kill = not (S >= PILOT_S_MIN and N >= PILOT_N_MIN)
    spread = vb > SPREAD_STOP ** 2
    status = KILL if kill else SPREAD if spread else PASS
    sw = math.sqrt(vw)
    return {"status": status, "pass": status == PASS, "S": S, "N": N, "copy_deals": len(world), "deals": len(deals),
            "B": float(Fraction(S, len(world))), "spread_blinds": math.sqrt(vb), "spread_wins": sw,
            "spread_stop": spread, "kill": kill, "win_mde_fresh": 2.80 * sw / math.sqrt(1500)}


def fresh_verdict(cand: dict, par: dict) -> dict:
    """V-B (section 7) over complete copy-deal sets: per deal Db(d), Dw(d) = mean over the copies of (candidate -
    parent); D, SE and the 95% interval by round28_check.interval. HELPS when the blinds interval is wholly above zero
    and the win point estimate is >= 0 (decided on the integer win sum); HURTS when it is wholly below zero; else
    UNRESOLVED. The win interval is always reported."""
    if sorted(cand) != sorted(par):
        raise SystemExit("the fresh verdict needs both arms on the same copy-deals")
    deals = sorted({d for _, d in par})
    copies = sorted({k for k, _ in par})
    db = [sum(cand[(k, d)]["blinds"] - par[(k, d)]["blinds"] for k in copies) / len(copies) for d in deals]
    dw = [sum(cand[(k, d)]["won"] - par[(k, d)]["won"] for k in copies) / len(copies) for d in deals]
    win_sum = sum(cand[key]["won"] - par[key]["won"] for key in par)
    bi, wi = r29.interval(db), r29.interval(dw)
    verdict = HELPS if bi["lower"] > 0 and win_sum >= 0 else HURTS if bi["upper"] < 0 else UNRESOLVED
    return {"verdict": verdict, "blinds": bi, "wins": wi, "win_sum": win_sum, "copy_deals": len(par),
            "deals": len(deals), "win_pp": 100 * wi["P"], "win_interval_pp": [100 * wi["lower"], 100 * wi["upper"]],
            "win_interval_includes_loss": wi["lower"] < 0, "win_interval_includes_zero": wi["lower"] <= 0 <= wi["upper"]}


def secondary(cand: dict, par: dict, par_is_world: bool) -> dict:
    """Section 9's descriptive readouts over {(copy, deal): summary} of both arms (the parent arm is pairs.csv's world
    on the pilot): per lineage the blinds and win differences with intervals, wins gained and lost, mean blinds and
    win rate per arm, where games end, the Boss-loss share at Antes 4-8, scripted-rule activity and cost per arm."""
    copies, deals = sorted({k for k, _ in par}), sorted({d for _, d in par})
    lineage = {str(k): {"blinds": r29.interval([cand[(k, d)]["blinds"] - par[(k, d)]["blinds"] for d in deals]),
                        "wins": r29.interval([cand[(k, d)]["won"] - par[(k, d)]["won"] for d in deals])}
               for k in copies}

    def arm(games: dict, live: bool) -> dict:
        n = len(games)
        ends = collections.Counter(f"{g['end_ante']}/{g['end_slot']}" for g in games.values())
        boss = {str(a): sum(1 for g in games.values() if not g["won"] and g["end_slot"] == "Boss"
                            and g["end_ante"] == a) / n for a in BOSS_ANTES}
        out = {"games": n, "mean_blinds": sum(g["blinds"] for g in games.values()) / n,
               "win_rate": sum(g["won"] for g in games.values()) / n, "ends": dict(sorted(ends.items())),
               "boss_loss_share": boss}
        if live:
            out["activity"] = {f: sum(g[f] for g in games.values()) for f in ACTIVITY}
            out["ckpt_seconds_per_game"] = sum(g["seconds"] for g in games.values()) / n
            out["ckpt_bytes_per_game"] = sum(g["bytes"] for g in games.values()) / n
        return out
    return {"lineages": lineage,
            "wins_gained": sum(1 for key in par if cand[key]["won"] and not par[key]["won"]),
            "wins_lost": sum(1 for key in par if par[key]["won"] and not cand[key]["won"]),
            "candidate": arm(cand, True), "parent": arm(par, not par_is_world),
            "parent_source": "pairs.csv world_*" if par_is_world else "live"}


# ------------------------------------------------------------------------------------------------ receipts
COVERAGE = ("lhf_decisions", "rr_swaps", "ao_changing_firings")
PAIRS_DIR = ROOT / "data" / "round34_p_lhf"
PANEL_DEALS = range(100000, 100300)


def _driver():
    import round34_run as D
    return D


def per_game_e2e(man: dict, done: dict) -> dict[tuple[str, int], str]:
    """{(agent, deal): end-to-end worker-s} for the one-game chunks timed exactly once in any segment (done.json timings
    gathers every segment's OUT/timings). A game written by a chunk whose segment was stopped before the chunk finished
    has none, and so has a chunk timed twice (ambiguous evidence)."""
    import round33_run as R
    from collections import Counter
    deal_of = {(job[0], tag): job[3][0] for job, tag in R.chunks(man) if len(job[3]) == 1}
    once = {k for k, c in Counter((a, tag) for a, tag, _, _ in done["timings"]).items() if c == 1}
    return {(a, deal_of[(a, tag)]): str(s) for a, tag, s, n in done["timings"]
            if n == 1 and (a, tag) in deal_of and (a, tag) in once}


def mean_worker_s(done: dict, games: int) -> tuple[Fraction | None, int]:
    """(the stage's mean end-to-end worker-s per game, chunks timed once): over every segment's timed chunks (done.json
    timings). The mean is None unless exactly `games` distinct one-game chunks are each timed once: a missing, doubled
    or multi-game sample leaves the price unresolved (the caller checks those chunks are its expected games)."""
    D = _driver()
    from collections import Counter
    rows = done["timings"]
    count = Counter((a, tag) for a, tag, _, _ in rows)
    if len(rows) != games or len(count) != games or any(n != 1 for *_, n in rows):
        return None, sum(c == 1 for c in count.values())
    return sum((D.frac(t[2]) for t in rows), Fraction(0)) / games, games


def arm_bytes(games: dict, done: dict) -> dict[str, str]:
    """Bytes per game: the output's (done.json `bytes` over its games) and each arm's, the output's bytes shared out by
    each arm's checkpoint line bytes."""
    D = _driver()
    total = sum(g["bytes"] for g in games.values())
    out = {"all": D.dec(Fraction(done["bytes"], len(games)))}
    for kind in ("parent", "candidate"):
        mine = [g["bytes"] for (a, _), g in games.items() if a == agent(kind, copy_of(a))]
        if mine:
            out[kind] = D.dec(Fraction(sum(mine), len(mine)) * Fraction(done["bytes"], total))
    return out


def smoke_outcome(out: Path, cert: dict, other: Path | None, archive: Path = ARCHIVE) -> dict:
    """Section 5 on a certified smoke OUT: the parent replays against the archive (smoke_report), every game's validity
    and identity on the launch host, the coverage over the 24 games, the cross-host candidate comparison when the
    other host's smoke has a receipt (`other`: that OUT, bound by its receipt's checkpoint set), and the measurements
    the next launches read: per-game worker-s (end-to-end, checkpoint, archived), bytes per game, m and swap."""
    D = _driver()
    man, done, host = cert["manifest"], cert["done"], cert["manifest"]["host_key"]
    keys = {(a, d) for a, ds in man["deals"]["lists"].items() for d in ds}
    scan = scan_output(out, man["deals"]["lists"], host, keep=frozenset(keys))
    comp = smoke_report(out, "smoke_parent", archive, host)
    cover = {f: sum(g[f] for g in scan["games"].values()) for f in COVERAGE}
    e2e, table = per_game_e2e(man, done), smoke_table()
    games = {"parent": {}, "candidate": {}}
    for (a, d), g in sorted(scan["games"].items()):
        kind = "parent" if a == agent("parent", copy_of(a)) else "candidate"
        row = {"e2e": e2e.get((a, d)), "ckpt": str(g["seconds"]), "bytes": g["bytes"]}
        if kind == "parent":
            row["archived"] = str(reference((copy_of(a), d), table[(copy_of(a), d)], archive)["seconds"])
        games[kind][f"{copy_of(a)}:{d}"] = row
    cross = None
    other_key = "smoke_mac" if host == "linux" else "smoke_linux"
    have = D.present_receipts()
    if other_key in have:
        if other is None:
            raise SystemExit(f"the {other_key} receipt exists: give its OUT (--other-smoke) for the cross-host comparison")
        cross = cross_host(scan["full"], other, have[other_key])
    status = "PASS" if (comp["pass"] and not scan["failures"] and all(cover.values())
                        and (cross is None or cross["pass"])) else "FAIL"
    return {"status": status, "pass": status == "PASS",
            "comparator": {"pass": comp["pass"], "live_digest": comp["live_digest"],
                           "results": [{k: r[k] for k in ("key", "fill", "result", "identity", "play")} |
                                       {"first": None if r["first"] is None else
                                        {k: r["first"][k] for k in ("stream", "index", "keys", "step")}}
                                       for r in comp["results"]]},
            "validity": scan["failures"], "coverage": {**cover, "pass": all(cover.values())}, "cross_host": cross,
            "games": games, "bytes_per_game": arm_bytes(scan["games"], done),
            "rss": D.rss_over_segments(out, cert["segments"]), "memory": done["memory"]}


def cross_host(mine: dict, other: Path, receipt: tuple[str, dict]) -> dict:
    """The candidate games of this smoke against the other host's (its OUT bound by the checkpoint set its receipt
    certified): round31_check.end_to_end_failures on the same streams and outcomes, timing dropped; a differing game
    names its first differing stream, key and step."""
    import round33_run as R
    sha, doc = receipt
    if R.ckpt_set_sha256(R.ckpt_sha256(other)) != doc["certified"]["ckpt_set_sha256"]:
        raise SystemExit(f"{other}: its checkpoints are not the ones the {doc['key']} receipt certified")
    theirs = replay_games(other, "smoke_candidate")
    diffs = []
    for a, d in sorted(rss.round34_list("smoke_candidate")):
        lab = f"{a} deal {d}"
        x, y = theirs.get((a, d)), mine.get((a, d))
        if x is None or y is None:
            diffs.append({"game": lab, "failures": ["missing on one host"], "first": None})
        elif bad := r31.end_to_end_failures(lab, x, y, False):
            f = first_difference(x, y, False, bad)
            diffs.append({"game": lab, "failures": bad[:5],
                          "first": None if f is None else {k: f[k] for k in ("stream", "index", "keys", "step")}})
    return {"other": doc["key"], "other_receipt_sha256": sha, "other_manifest_sha256": doc["manifest_sha256"],
            "games": len(rss.round34_list("smoke_candidate")), "pass": not diffs, "differences": diffs}


def pilot_outcome(out: Path, cert: dict) -> dict:
    """Section 6 on a certified pilot OUT: complete and valid, then the K-O gate against pairs.csv's world, the
    secondary readouts, the mean candidate worker-s per game and bytes per game."""
    scan = scan_output(out, cert["manifest"]["deals"]["lists"], cert["manifest"]["host_key"])
    if scan["failures"]:
        raise SystemExit("the pilot is unresolved (a missing or invalid game): " + "; ".join(scan["failures"][:5]))
    cand = by_copy(scan["games"], "candidate")
    world = world_outcomes(cand)
    gate = pilot_gate(cand, world)
    D = _driver()
    mean, timed = mean_worker_s(cert["done"], len(cand))
    if set(per_game_e2e(cert["manifest"], cert["done"])) != set(scan["games"]):
        mean = None                                      # the timed chunks are not exactly the pilot's games
    return {**gate, "mean_candidate_worker_s": None if mean is None else D.dec(mean),
            "timing": {"games": len(cand), "timed": timed, "complete": mean is not None},
            "bytes_per_game": arm_bytes(scan["games"], cert["done"]), "secondary": secondary(cand, world, True)}


def fresh_outcome(out: Path, cert: dict) -> dict:
    """Section 7 on a certified, complete fresh OUT: V-B and the secondary readouts."""
    scan = scan_output(out, cert["manifest"]["deals"]["lists"], cert["manifest"]["host_key"])
    if scan["failures"]:
        raise SystemExit("the fresh stage is unresolved (a missing or invalid game): " + "; ".join(scan["failures"][:5]))
    cand, par = by_copy(scan["games"], "candidate"), by_copy(scan["games"], "parent")
    v = fresh_verdict(cand, par)
    return {**v, "status": v["verdict"], "pass": v["verdict"] == HELPS,
            "bytes_per_game": arm_bytes(scan["games"], cert["done"]), "secondary": secondary(cand, par, False)}


def panel_keys_failures(results: list[dict]) -> list[str]:
    """The certified panel's results are exactly the three candidate copies on LHF2RR78AOa4, each on 100000-100299 once."""
    want = sorted((agent("candidate", k), ARM) for k in COPIES)
    got = sorted((r.get("agent"), r.get("arm")) for r in results)
    if got != want:
        return [f"panel jobs {got} are not exactly {want}"]
    return [f"{r['agent']}: deals are not 100000-100299 once each (integers)" for r in results
            if any(type(x["seed"]) is not int for x in r["rows"])
            or sorted(x["seed"] for x in r["rows"]) != list(PANEL_DEALS)]


def panel_outcome(out: Path, cert: dict) -> dict:
    """Section 8 on a certified panel OUT: complete and valid with exactly the 3 x 300 keys (else unresolved, no
    receipt, as pilot_outcome and fresh_outcome), then each copy's mean blinds and wins."""
    scan = scan_output(out, cert["manifest"]["deals"]["lists"], cert["manifest"]["host_key"])
    data = json.loads(rf.read_bytes(Path(out) / "results.json"))
    if bad := scan["failures"] + panel_keys_failures(data["results"]):
        raise SystemExit("the panel is unresolved (a missing or invalid game): " + "; ".join(bad[:5]))
    cand = by_copy(scan["games"], "candidate")
    return {"status": "VALID", "pass": True, "validity": [],
            "per_copy": {str(k): {"mean_blinds": sum(g["blinds"] for (kk, _), g in cand.items() if kk == k) / 300,
                                  "wins": sum(g["won"] for (kk, _), g in cand.items() if kk == k)} for k in COPIES}}


def write_receipt(out: Path, other: Path | None = None, archive: Path = ARCHIVE) -> tuple[Path, str]:
    """Certify OUT (round34_run.certify: with the receipts its manifest bound at launch, committed at those sha256s),
    compute its stage's outcome, reconcile the shared smoke + pilot allocation exactly (unrounded active / factor and
    peak bytes of every shared receipt, each committed, plus this output), and publish the `round34-receipt-v1`
    receipt once (publish_once). Returns (path, sha256)."""
    D = _driver()
    cert = D.certify(out)
    man, key = cert["manifest"], cert["key"]
    stage, host = man["stage"], man["host_key"]
    have = D.present_receipts()
    outcome = {"smoke": lambda: smoke_outcome(out, cert, other, archive), "pilot": lambda: pilot_outcome(out, cert),
               "fresh": lambda: fresh_outcome(out, cert), "panel": lambda: panel_outcome(out, cert)}[stage]()
    active = D.frac(cert["active"])
    factor = (man["balance"] or {}).get("factor")
    mac_eq = active if factor is None else active / D.frac(factor)
    if stage in D.SHARED:                                # every committed shared receipt, exact, and this output
        others = {k: d for k, (_, d) in have.items() if k in ("smoke_mac", "smoke_linux", "pilot") and k != key}
        D.check_committed(have, others)                  # an uncommitted shared receipt would undercount the spend
        spent = mac_eq + sum((D.mac_equivalent(D.Charge(d["host"], D.frac(d["watchdog"]["active"]),
                                                        None if d["watchdog"]["factor"] is None
                                                        else D.frac(d["watchdog"]["factor"])))
                              for d in others.values()), Fraction(0))
        disk = cert["peak_bytes"] + sum(d["watchdog"]["peak_bytes"] for d in others.values())
        if spent > D.ALLOCATION_S or disk > D.SHARED_DISK:
            raise SystemExit(f"{key}: the shared smoke + pilot allocation is overdrawn with {sorted(others)} "
                             f"({D.dec(spent)} of {D.ALLOCATION_S} Mac-equivalent s, {disk} of {D.SHARED_DISK} bytes); "
                             f"unresolved")
    doc = {"schema": D.RECEIPT_SCHEMA, "stage": stage, "host": host, "key": key, "out": Path(out).resolve().name,
           "manifest_sha256": cert["manifest_sha256"],
           "lists": {n: rss.ROUND34_LIST_SHA256[n] for n in D.STAGES[stage].lists},
           "certified": {k: cert[k] for k in ("done_sha256", "ckpt_set_sha256", "results_sha256", "ledger_sha256")},
           "watchdog": {"active": cert["active"], "peak_bytes": cert["peak_bytes"], "factor": factor,
                        "mac_equivalent": D.dec(mac_eq)},
           "workers": man["workers"], "status": outcome["status"], "pass": outcome["pass"], "outcome": outcome}
    doc = json.loads(json.dumps(doc, default=str))
    D.check_receipt(doc, key)
    D.RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
    p = D.receipt_path(key)
    return p, publish_once(p, raw)                       # written once; a stage is certified once


def publish_once(path: Path, raw: bytes) -> str:
    """Publish `raw` at `path` once, all or nothing: the bytes go to a temporary file beside it (flushed and synced),
    then a hard link creates the final name, which never exists torn. A retry keeps a final file with the same bytes
    and refuses different ones; an interrupted attempt's temporary file is left in place. Returns the sha256."""
    path = Path(path)
    if path.exists():
        if path.read_bytes() != raw:
            raise SystemExit(f"{path} exists with other bytes; a published file is never replaced")
        return sha256(raw)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        view = memoryview(raw)
        while view:
            view = view[os.write(fd, view):]
        os.fsync(fd)
    finally:
        os.close(fd)
    try:
        os.link(tmp, path)
    except FileExistsError:
        if path.read_bytes() != raw:
            raise SystemExit(f"{path} appeared with other bytes; a published file is never replaced")
    finally:
        tmp.unlink()
    dfd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)
    return sha256(raw)


def stage_evidence(out: Path, stage: str) -> tuple[dict, dict]:
    """The checks every export runs first: OUT certifies, the receipts its manifest bound at launch are committed at
    those sha256s (round34_run.check_bindings), it is the `stage` output its own committed receipt binds (manifest,
    done, checkpoint set, results and ledger hashes), and every game is still valid. (cert, receipt)."""
    D = _driver()
    cert = D.certify(out)
    if cert["manifest"]["stage"] != stage:
        raise SystemExit(f"{out} is a {cert['manifest']['stage']} output, not {stage}")
    have = D.present_receipts()
    for k, sha in sorted(cert["manifest"]["receipts"].items()):    # the launch bindings first (Sol r1 2, Gemini 1)
        if k not in have or have[k][0] != sha:
            raise SystemExit(f"the {k} receipt {out}'s manifest bound at launch (sha256 {sha}) is "
                             f"{'missing' if k not in have else 'not those bytes now'}; nothing exported")
    if cert["key"] not in have:
        raise SystemExit(f"no committed {cert['key']} receipt; write it first (round34_check.py receipt)")
    D.check_bindings(cert["manifest"], have)
    D.check_committed(have, [cert["key"]])
    doc = have[cert["key"]][1]
    if doc["manifest_sha256"] != cert["manifest_sha256"] or doc["out"] != Path(out).resolve().name or \
            doc["certified"] != {k: cert[k] for k in ("done_sha256", "ckpt_set_sha256", "results_sha256",
                                                     "ledger_sha256")}:
        raise SystemExit(f"{out} is not the output the {cert['key']} receipt certified")
    if bad := scan_output(out, cert["manifest"]["deals"]["lists"], cert["manifest"]["host_key"])["failures"]:
        raise SystemExit(f"{out}: invalid games: " + "; ".join(bad[:5]))
    return cert, doc


PAIR_COLUMNS = ("stage", "copy", "deal", "candidate_blinds", "candidate_won", "candidate_end_ante", "candidate_end_slot",
                "parent_source", "parent_blinds", "parent_won", "parent_end_ante", "parent_end_slot")


def export_pairs(out: Path) -> Path:
    """data/round34_p_lhf/<stage>_pairs.csv for a certified pilot or fresh output with its receipt: one row per copy-deal
    (the pilot's parent side is pairs.csv's world). Written once."""
    stage = json.loads((Path(out) / "manifest.json").read_text()).get("stage")
    if stage not in ("pilot", "fresh"):
        raise SystemExit("pairs are exported for the pilot and the fresh stage only")
    cert, _ = stage_evidence(out, stage)
    games = scan_output(out, cert["manifest"]["deals"]["lists"], cert["manifest"]["host_key"])["games"]
    cand = by_copy(games, "candidate")
    par, source = (world_outcomes(cand), "world") if stage == "pilot" else (by_copy(games, "parent"), "live")
    rows = [{"stage": stage, "copy": k, "deal": d,
             **{f"candidate_{f}": cand[(k, d)][f] for f in ("blinds", "won", "end_ante", "end_slot")},
             "parent_source": source, **{f"parent_{f}": par[(k, d)][f] for f in ("blinds", "won", "end_ante", "end_slot")}}
            for k, d in sorted(cand)]
    PAIRS_DIR.mkdir(parents=True, exist_ok=True)
    p = PAIRS_DIR / f"{stage}_pairs.csv"
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(PAIR_COLUMNS), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    publish_once(p, buf.getvalue().encode())
    return p


def panel_recorded(data_dir: Path, results: list[dict], th: dict) -> bool:
    """The export finished: rust_shop_panel.record's three shared tables (each replaced whole) hold the panel rows, and
    every cell file it writes for `results` is on disk with the content it writes (decompressed: `raw_files.read_bytes`).
    The cell files are not synced, so after a power loss the shared tables can survive a missing or torn cell file; the
    files are found by recording `results` again into a scratch folder."""
    import tempfile
    import zlib

    import rust_shop_panel as rsp
    names = {f"{r['agent']}+shop{r['arm']}" for r in results}

    def agents(name: str) -> set[str]:
        p = Path(data_dir) / name
        return {row["agent"].removesuffix(" greedy") for row in csv.DictReader(open(p))} if p.exists() else set()
    if not all(names <= agents(n) for n in ("eval_summary.csv", "eval_histogram.csv", "per_seed.csv")):
        return False
    def same(want: Path, have: Path) -> bool:
        try:
            return rf.read_bytes(have) == rf.read_bytes(want)
        except (OSError, EOFError, zlib.error):          # missing, torn or garbled: incomplete
            return False
    with tempfile.TemporaryDirectory() as tmp:
        rsp.record(results, th, "scratch", out=Path(tmp))
        for r in results:
            want, have = (rsp.baseline_folder(Path(root), r["agent"], r["arm"]) for root in (tmp, data_dir))
            if not all(same(f, have / f.name) for f in want.iterdir() if not f.name.startswith(".")):
                return False
    return True


def export_panel(out: Path, entry: str) -> None:
    """The certified panel exporter (section 8, 13 item 4): the evidence checks, the exact 3 x 300 panel keys, then
    rust_shop_panel.record_results (rows `shop26c2p1_s{k}+ov2+shopLHF2RR78AOa4`). A finished export (`panel_recorded`)
    is never replaced; an interrupted or incomplete one is written again whole from the same certified OUT, so its cell
    folders are replaced (the generic CLI keeps its own overwrite policy)."""
    import argparse as ap

    import reevaluate
    import rust_shop_panel as rsp
    cert, doc = stage_evidence(out, "panel")
    if doc["pass"] is not True:
        raise SystemExit(f"the panel receipt says {doc['status']}; nothing recorded")
    data = json.loads(rf.read_bytes(Path(out) / "results.json"))
    if bad := panel_keys_failures(data["results"]):
        raise SystemExit("nothing recorded: " + "; ".join(bad))
    if panel_recorded(reevaluate.data_dir(), data["results"], data["thresholds"]):
        raise SystemExit("the panel rows are recorded already; a finished export is never replaced (nothing changed)")
    rsp.record_results(ap.Namespace(export_arm_a=False, entry=entry, ownshop_name="+ownshop", overwrite=True),
                       data["results"], data["thresholds"])


# ------------------------------------------------------------------------------------------------ dev replay
def _dev_game(args: tuple) -> dict:
    import dataclasses

    import rust_shop_panel as rsp
    name, d, ckpt = args
    th = dataclasses.asdict(rss.ARM_THRESHOLDS.get(ARM, rss.THRESHOLDS))
    t0 = time.perf_counter()
    rsp.run_job((name, ARM, 1, (int(d),), th), ckpt=str(ckpt), tag=f"_{d}")
    return {"agent": name, "deal": d, "wall": time.perf_counter() - t0}


def dev_replay(out: Path, name: str, workers: int) -> dict:
    """Play one list's games, one game per job, into a fresh OUT/ckpt under that list's Round 34 admission (a build
    check only; round34_run.py is the stage driver)."""
    import os
    from concurrent.futures import ProcessPoolExecutor

    import machine
    stage = next(s for s, v in rss.ROUND34_STAGES.items() if name in v["lists"])
    if stage != "smoke":
        raise SystemExit("dev-replay plays a smoke list only")
    if Path(out).exists() and any(Path(out).iterdir()):
        raise SystemExit(f"{out} is not empty: a dev replay writes into a fresh folder")
    games = [tuple(ln.split(" ")) for ln in rss.round34_list_path(name).read_text().splitlines()]
    rss.round34_list(name)                                   # the pin, before anything plays
    if bad := [m for a in sorted({a for a, _ in games}) for m in model_failures(a)]:
        raise SystemExit("; ".join(bad))
    os.environ[rss.ROUND34_ADMISSION_ENV] = json.dumps({"stage": stage, "lists": [
        {"name": name, "sha256": rss.ROUND34_LIST_SHA256[name]}]}, sort_keys=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "scripts", "native", "notes/decisions/rust_port/round34"],
                           cwd=ROOT, capture_output=True, text=True).stdout
    ckpt = Path(out) / "ckpt"
    ckpt.mkdir(parents=True)
    t0 = time.time()
    with ProcessPoolExecutor(workers, initializer=machine.cap_torch_threads, initargs=(1,)) as pool:
        done = list(pool.map(_dev_game, [(a, int(d), ckpt) for a, d in games]))
    files = {f"{g['agent']}_{g['deal']}": ckpt / f"{g['agent']}_{ARM}_{g['deal']}.jsonl" for g in done}
    rec = {"list": name, "list_sha256": rss.ROUND34_LIST_SHA256[name], "head": head, "dirty": dirty, "workers": workers,
           "host": host_platform(), "wall_seconds": time.time() - t0,
           "games": [{**g, "seconds": json.loads(files[f"{g['agent']}_{g['deal']}"].read_text())["seconds"],
                      "bytes": files[f"{g['agent']}_{g['deal']}"].stat().st_size} for g in done]}
    (Path(out) / "run.json").write_text(json.dumps(rec, indent=1) + "\n")
    return rec


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("lists")
    p.add_argument("--write", action="store_true", help="write the list files and the smoke table")
    p = sub.add_parser("smoke")
    p.add_argument("out", type=Path)
    p.add_argument("--list", default="smoke_parent")
    p.add_argument("--json", type=Path)
    p = sub.add_parser("dev-replay")
    p.add_argument("out", type=Path)
    p.add_argument("--list", default="smoke_parent")
    p.add_argument("--workers", type=int, default=None)
    p = sub.add_parser("receipt", help="certify OUT, compute its stage's outcome and write its receipt once")
    p.add_argument("out", type=Path)
    p.add_argument("--other-smoke", type=Path, default=None, help="smoke: the other host's certified smoke OUT")
    p.add_argument("--archive", type=Path, default=ARCHIVE)
    p = sub.add_parser("export-pairs", help="pilot or fresh: data/round34_p_lhf/<stage>_pairs.csv")
    p.add_argument("out", type=Path)
    p = sub.add_parser("export-panel", help="the certified panel's rows through rust_shop_panel.record_results")
    p.add_argument("out", type=Path)
    p.add_argument("--entry", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "receipt":
        path, sha = write_receipt(a.out, a.other_smoke, a.archive)
        doc = json.loads(path.read_text())
        print(json.dumps({k: doc[k] for k in ("key", "status", "pass", "watchdog", "workers")}, indent=1))
        print(f"receipt {path} sha256 {sha}")
        return 0 if doc["pass"] else 1
    if a.cmd == "export-pairs":
        print(f"wrote {export_pairs(a.out)}")
        return 0
    if a.cmd == "export-panel":
        export_panel(a.out, a.entry)
        return 0
    if a.cmd == "lists":
        texts = {**{f"{n}.txt": t for n, t in build_lists().items()}, SMOKE_TABLE.name: build_smoke_table()}
        for fname, t in texts.items():
            if a.write:
                LIST_DIR.mkdir(parents=True, exist_ok=True)
                (LIST_DIR / fname).write_text(t)
            f = LIST_DIR / fname
            state = "absent" if not f.exists() else "matches" if f.read_text() == t else "DIFFERS"
            print(f"{fname}\t{sha256(t.encode())}\t{len(t.splitlines())} lines\tcommitted file {state}")
        return 0
    if a.cmd == "dev-replay":
        import machine
        print(json.dumps(dev_replay(a.out, a.list, a.workers or machine.recommended_workers()), indent=1))
        return 0
    rep = smoke_report(a.out, a.list)
    for r in rep["results"]:
        k, d = r["key"]
        print(f"copy {k} deal {d} {'fill' if r['fill'] else 'played'}: {r['result']}")
        for m in r["identity"] + r["play"]:
            print(f"  {m}")
        if r["first"]:
            f = r["first"]
            print(f"  first difference: stream {f['stream']} row {f['index']} step {f['step']} keys {f['keys']}")
    print("PASS" if rep["pass"] else "FAIL")
    if a.json:
        a.json.write_text(json.dumps(rep, indent=1, default=str) + "\n")
    return 0 if rep["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
