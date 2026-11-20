"""Round 27 (notes/decisions/rust_port/round27_plan.md, frozen): rule RR78 (shop25's RR with its scope Antes 4-8), arm
LH2RR78AOa4 against the control LH2RRAOa4, on the fixed shop13c finals (+ov2). Lists, archive pins, evidence gates,
Stage A's sizing readout, Stage B's verdict, the smoke check and the cross-machine identity compare. Plays nothing,
never calls git, not on the play path. Built on shop25_check's per-game checks.

    round27_check.py pin-archive --set stageA|smoke --archive DIR --out FILE
    round27_check.py lists-a  --pins FILE --archive DIR --out-dir DIR
    round27_check.py lists-b  --stage B|smoke --control OUT [OUT ..] --deals START N [--copies K ..] --build-head SHA
                              --out FILE [--platform mac|linux]
    round27_check.py stage-a  --pins FILE --archive DIR --treatment OUT [..] --rerun OUT [..] --treatment-list FILE
                              --rerun-list FILE --build-head SHA --out READOUT.json [--sizing-out SIZING.json]
                              [--platform mac] [--control-seconds S --treatment-seconds S --skip-seconds S]
    round27_check.py stage-b  --schedule chunks.tsv --sizing SIZING.json --build-head SHA --out READOUT.json
                              [--council-confirmed REF]
    round27_check.py chunk    --chunk ID --control OUT --treatment OUT|- --deals START N --list-sha256 SHA
                              --build-head SHA [--machine mac|linux]
    round27_check.py smoke    --pins FILE --archive DIR --control OUT --treatment OUT --build-head SHA --out SMOKE.json
                              [--platform mac]
    round27_check.py identity --a OUT [..] --b OUT [..] --out ID.json [--supplement]

**Eligible pair** (plan section 3): the control game has an events row with phase `shop`, action `NextRound`, rule ''
and ante 7 or 8. **Treatment set**: eligible pairs, plus ineligible pairs with blinds >= 18 (must equal their control),
plus the skip sample: ineligible pairs with blinds 15-17 chosen by hash (Stage A: the first 10 per copy by
sha256("r27skipA:<copy>:<deal>"); Stage B and the smoke: int(sha256("r27skipB:<copy>:<deal>"), 16) % 10 == 0). Stage A's
control rerun: per copy, eligible pairs ranked by sha256("r27rerunA:<copy>:<deal>"), the first 4 on 965050-965249 and
the first 12 below. List files hold 'agent deal' lines (rust_shop_panel --lh-deal-list), copy then deal ascending.

**Gates** (plan section 4; each a list of failures, PASS when all are empty):
1 `complete`: the expected (copy, deal, arm) set rebuilt from the controls equals the parsed lists and the games played,
  each once; every out finished (results.json[.gz]), its games exactly its manifest's deals.
2 `pins`: gameplay identity without `model`, `thresholds`, `engine_by_chunk` and the engine equals shop25's recorded
  LH2RRAOa4 identity (treatment: plus `rr78` = replacement_rule.rr78_config()); thresholds equal shop25's; the engine is
  the exact wheel of the platform (archived chunks: round25/chunks.tsv owner; new outs: --platform or the schedule);
  models by sha256; every new out's manifest at the build head, no scorer override, one dependency set, its identity
  digests those of the games.
3 `exits`: one RR k = 0 row per agent shop exit in the arm's scope (control 4-6, treatment 4-8), consecutive k inside
  each firing (shop25_check.exit_failures); the agent exits at Antes 7 and 8 equal the AO firings there, per game.
4 `firing_match`: the treatment's Ante 4-6 rr_log rows equal the control's, timing keys removed; its other rows follow
  them, all at Antes 7-8.
5 `prefix`: cut at the treatment's first rule-labelled event of a 7-8 firing that takes a step (`events_before` of that
  firing); events before it equal, blind rows with blind_no <= its blinds_done equal and complete; the control has no
  rule event at Antes 7-8. Without a 7-8 step: the game row without rule fields, blind rows, events and steps equal.
6 `end_to_end`: control reruns, skip-sample pairs and ineligible pairs with blinds >= 18 equal their recorded control,
  row and every stream, shop25's timing keys removed.
7 `accounting`: shop25's accounting and loopholes (steps, reroll debit, floor), LH's scope, the ante never falls.

**stage-a** (descriptive, no verdict): any gate failing is INVALID EVIDENCE. D_A per deal = mean over copies of
(treatment - control) blinds, unplayed pairs 0; mean, 95% interval 1.96 x sd(ddof 1) / sqrt(1250). Exposed game: a rule
swap (any k) at a firing at Ante 7-8. Stops S1-S6 (plan section 4); the sizing record (section 5): s_plan = 1.10 x s_A,
N = ceil(7.85 s_plan^2 / 0.05^2) up to a multiple of 50, at least 600; SIZED (N <= 1500), COUNCIL_CONFIRM (<= 2000);
the HELPS exposure floor ceil(min_A_count x N / 2500).

**stage-b**: the schedule (tab-separated: chunk start n machine control_out treatment_out list_sha256 status; status
done / counted, or excluded / not_counted / cancelled / partial; treatment_out '-' when the chunk's list is empty for all
copies) must tile 966000 + N with counted chunks. Per chunk the gates above with the chunk's control; one machine and
wheel per chunk; one build head for all. P = mean over deals of the copy-mean zero-filled difference. Verdict order:
INVALID EVIDENCE; HURTS (upper < 0); HELPS (lower > 0 and every copy at the exposure floor) else INSUFFICIENT
EXPOSURE; NO MEASURED READING. `lists-b` and `chunk` (one finished chunk, validity only) print gates, counts and
hashes, never an outcome.
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import csv
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import replacement_rule as rao  # noqa: E402
import shop09_check as sc  # noqa: E402
import shop10_check as s10  # noqa: E402
import shop14_check as s14  # noqa: E402
import shop20_check as s20  # noqa: E402
import shop21_check as c21  # noqa: E402
import shop22_check as c22  # noqa: E402
import shop25_check as c25  # noqa: E402

CTRL, TREAT = "LH2RRAOa4", "LH2RR78AOa4"
COPIES = (1, 2, 3)
LATE = (7, 8)
STAGE_A = range(964_000, 965_250)
LINUX_A = range(965_050, 965_250)            # Stage A pairs recorded on Linux (B23-B26)
STAGE_B = range(966_000, 968_000)
SMOKE = range(963_000, 963_020)
IDENTITY, SUPPLEMENT = range(968_000, 968_020), range(968_020, 968_060)
RERUN_LINUX, RERUN_MAC, SKIP_A = 4, 12, 10
SKIP_BLINDS = (15, 16, 17)
WIN_BLINDS = 24
STREAM_NAMES = ("events", "hand_events", "offers", "blinds", "hands", "game_end", "af_changes", "af_sales", "ao_log",
                "lh_log", "rr_log", "rr_track")
EXPORT_KEYS = ("model", "thresholds", "engine_by_chunk", "engine")
TIMING_KEYS = c25.TIMING_KEYS
PINS, PLATFORM_ENGINES = c25.PINS, c25.PLATFORM_ENGINES
SHOP25_IDENTITY = ROOT / "data" / "shop25_rr_964000" / "shop_baseline"
SHOP25_CHUNKS = ROOT / "notes" / "decisions" / "rust_port" / "round25" / "chunks.tsv"
SHOP25_VB = ROOT / "notes" / "decisions" / "rust_port" / "round25" / "stageB" / "VB.json"
STAGE_A_PAIRS = ROOT / "notes" / "decisions" / "rust_port" / "round27" / "facts" / "stageA_pairs.tsv"
SMOKE_ARCHIVE = ("out/smoke/results.json.gz", "from_mac/identity_mac_r2/results.json.gz")
GATES = ("complete", "pins", "exits", "firing_match", "prefix", "end_to_end", "accounting")
# stop rules and sizing (plan sections 4-5)
S1_POOLED, S1_COPY, FAIL_MAX, UNDONE_MIN = 150, 40, 0.01, 30
TARGET, FUTILITY, S_MARGIN, N_COEF, N_STEP, N_MIN, N_COUNCIL, N_MAX = 0.05, 0.025, 1.10, 7.85, 50, 600, 1500, 2000
WALL, W_MAC = 1.10, 12
Z95 = 1.96
INVALID, PASS, STOP = "INVALID EVIDENCE", "PASS", "STOP"
SIZED, COUNCIL = "SIZED", "COUNCIL_CONFIRM"
HELPS, HURTS, NMR, NEX = "HELPS", "HURTS", "NO MEASURED READING", "INSUFFICIENT EXPOSURE"
ROUTES = {HELPS: "RR78 replaces RR in the reference shop rule; LH2RR78AOa4 is the next baseline",
          "LOW": "RR at its current floor adds less than the target at Antes 7-8; the next lever goes to the council",
          NMR: "recorded; not rerun without a new reason",
          INVALID: "no route; diagnosis to the council", NEX: "no route; diagnosis to the council"}
COUNTED, NOT_COUNTED = ("done", "counted"), ("excluded", "not_counted", "cancelled", "partial")
SIZING_TOOL = "round27_check sizing"
Refused = sc.Refused
rel, resolve, sha256_file, canonical = sc.rel, sc.resolve, sc.sha256_file, sc.canonical
by_seed, drop, strip_timing, _i = s20.by_seed, s20.drop, c25.strip_timing, c25._i  # noqa: SLF001


def agent(k: int) -> str:
    return f"shop13c_s{k}+ov2"


def copy_of(ag: str) -> int:
    for k in COPIES:
        if ag == agent(k):
            return k
    raise Refused(f"agent {ag} is not a shop13c copy")


def h(tag: str, k: int, deal: int) -> str:
    """The plan's hash: hex sha256 of the ASCII string '<tag>:<copy>:<deal>'."""
    return hashlib.sha256(f"{tag}:{k}:{deal}".encode("ascii")).hexdigest()


@contextlib.contextmanager
def scope(antes):
    """shop25_check's per-game checks read R_ANTES (RR's scope) and RR_ARMS (arms with an rr_log) as module globals;
    for the length of the block they read this arm's scope and know LH2RR78AOa4. Restored on any exit."""
    old = (c25.R_ANTES, c25.RR_ARMS)
    c25.R_ANTES, c25.RR_ARMS = tuple(antes), tuple(dict.fromkeys((*old[1], TREAT)))
    try:
        yield
    finally:
        c25.R_ANTES, c25.RR_ARMS = old


def antes_of(arm: str) -> tuple[int, ...]:
    return rao.ANTES_78 if arm == TREAT else rao.ANTES


# ------------------------------------------------------------------------------------------------ games
def games_of(jobs: list[tuple[str, dict]], arm: str) -> tuple[dict, list[str]]:
    """{(copy, deal): game} for one arm, a game = {row, every stream's rows of that deal, file, identity, seconds};
    a (copy, deal) twice is a failure."""
    out, bad = {}, []
    for f, j in jobs:
        if j.get("arm") != arm:
            continue
        k = copy_of(j["agent"])
        per = {s: by_seed(j[s]) for s in STREAM_NAMES if isinstance(j.get(s), list)}
        n = max(1, len(j.get("rows", [])))
        for r in j.get("rows", []):
            d = int(r["seed"])
            if (k, d) in out:
                bad.append(f"copy {k} {arm} deal {d} twice ({out[(k, d)]['file']}, {f})")
            out[(k, d)] = {"row": r, **{s: v.get(d, []) for s, v in per.items()}, "file": f,
                           "identity": j.get("identity"), "seconds_per_game": float(j.get("seconds") or 0.0) / n}
    return out, bad


def cell(games: dict, k: int, arm: str, deals) -> dict:
    """shop25_check's job shape (rows and stream lists) for copy k over `deals`."""
    job = {"agent": agent(k), "arm": arm, "rows": []}
    for d in deals:
        g = games.get((k, d))
        if g is None:
            continue
        job["rows"].append(g["row"])
        for s, v in g.items():
            if isinstance(v, list):
                job.setdefault(s, []).extend(v)
    return job


def exits78(game: dict) -> list[dict]:
    return [e for e in game.get("events", []) if e.get("phase") == "shop" and e.get("action") == "NextRound"
            and e.get("rule") == "" and _i(e.get("ante")) in LATE]


def eligible(game: dict) -> bool:
    return bool(exits78(game))


def expected_treatment(ctrl: dict, copies, deals, skip: str) -> dict[int, list[int]]:
    """{copy: deals} the treatment must play, from the control games (module docstring)."""
    out = {}
    for k in copies:
        el, hi, low = [], [], []
        for d in deals:
            g = ctrl[(k, d)]
            b = int(g["row"]["blinds"])
            if eligible(g):
                el.append(d)
            elif b >= 18:
                hi.append(d)
            elif b in SKIP_BLINDS:
                low.append(d)
        if skip == "A":
            low = sorted(low, key=lambda d: h("r27skipA", k, d))[:SKIP_A]
        else:
            low = [d for d in low if int(h("r27skipB", k, d), 16) % 10 == 0]
        out[k] = sorted(el + hi + low)
    return out


def eligible_below_18(ctrl: dict) -> int:
    """Section 3's descriptive count: eligible pairs whose control ended below 18 blinds."""
    return sum(1 for g in ctrl.values() if eligible(g) and int(g["row"]["blinds"]) < 18)


def rerun_sample(ctrl: dict) -> dict[int, list[int]]:
    out = {}
    for k in COPIES:
        el = sorted((d for d in STAGE_A if eligible(ctrl[(k, d)])), key=lambda d: h("r27rerunA", k, d))
        out[k] = sorted([d for d in el if d in LINUX_A][:RERUN_LINUX] + [d for d in el if d not in LINUX_A][:RERUN_MAC])
    return out


def list_text(lists: dict[int, list[int]]) -> str:
    return "".join(f"{agent(k)} {d}\n" for k in sorted(lists) for d in sorted(lists[k]))


def parse_list(path) -> tuple[dict[int, list[int]], str]:
    """({copy: deals}, sha256 of the bytes) of a list file; a deal twice is refused."""
    raw = resolve(path).read_bytes()
    out: dict[int, list[int]] = {k: [] for k in COPIES}
    for line in raw.decode().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            ag, d = line.split()
            k = copy_of(ag)
            if int(d) in out[k]:
                raise Refused(f"{path}: deal {d} twice for copy {k}")
            out[k].append(int(d))
    return out, hashlib.sha256(raw).hexdigest()


def keyset(lists: dict[int, list[int]]) -> set[tuple[int, int]]:
    return {(k, d) for k, v in lists.items() for d in v}


# ------------------------------------------------------------------------------------------------ inputs
def read_pins(path) -> list[tuple[str, str]]:
    """[(sha256, path relative to the archive)] of a sha256sum-format pin file."""
    out = []
    for line in resolve(path).read_text().splitlines():
        if line.strip():
            sha, p = line.split(None, 1)
            out.append((sha, p.strip().removeprefix("./")))
    return out


def load_archive(pins, archive: Path) -> tuple[list[tuple[str, dict]], dict, dict]:
    """(jobs, {file: thresholds}, {file: sha256}) of exactly the pinned files; a hash mismatch refuses."""
    jobs, th, shas = [], {}, {}
    for sha, p in read_pins(pins):
        f = archive / p
        doc, raw = c22.read_results_file(f)
        if hashlib.sha256(raw).hexdigest() != sha:
            raise Refused(f"{f}: sha256 is not the pinned {sha[:16]}")
        th[p], shas[p] = doc.get("thresholds"), sha
        jobs += [(p, j) for j in doc["results"]]
    return jobs, th, shas


def chunk_platforms() -> dict[str, str]:
    """{archive out folder: 'mac' | 'linux'} from shop25's chunk manifest (owner column)."""
    return {r["out"]: r["owner"] for r in csv.DictReader(open(SHOP25_CHUNKS), delimiter="\t")}


def read_out(folder) -> dict:
    """One --out folder: {path, doc, sha256, manifest, ckpt}. A folder without results.json[.gz] (a partial out) or
    without manifest.json refuses."""
    p = resolve(folder)
    res, ck = c22._out_files(p)  # noqa: SLF001
    if res is None:
        raise Refused(f"{rel(p)}: no results.json[.gz] (a partial out is not read)")
    if not (p / "manifest.json").exists():
        raise Refused(f"{rel(p)}: no manifest.json (every Round 27 out carries one)")
    doc, raw = c22.read_results_file(res)
    return {"path": rel(p), "doc": doc, "sha256": hashlib.sha256(raw).hexdigest(),
            "manifest": json.loads((p / "manifest.json").read_text()), "ckpt": ck}


def out_jobs(outs: list[dict]) -> list[tuple[str, dict]]:
    return [(o["path"], j) for o in outs for j in o["doc"]["results"]]


def recorded_identity(k: int) -> dict:
    return json.loads((SHOP25_IDENTITY / f"{agent(k)}+shop{CTRL}" / "identity.json").read_text())


def gameplay(ident) -> dict:
    return drop(ident, *EXPORT_KEYS)


# ------------------------------------------------------------------------------------------------ gates
def new_gates() -> dict[str, list[str]]:
    return {g: [] for g in GATES}


def pin_failures(games: dict, arm: str, platform_of, thresholds_of) -> list[str]:
    """Gate 2 on games: gameplay identity, thresholds, wheel per platform, model pin."""
    bad, seen = [], set()
    for (k, d), g in sorted(games.items()):
        key = (k, g["file"], sc.canonical(g["identity"]))
        if key in seen:
            continue
        seen.add(key)
        rec = recorded_identity(k)
        want = gameplay(rec) if arm == CTRL else {**gameplay(rec), "rr78": rao.rr78_config()}
        got = g["identity"] or {}
        lab = f"copy {k} {arm} ({g['file']})"
        if canonical(gameplay(got)) != canonical(want):
            bad.append(f"{lab}: gameplay identity differs in {sc.differing_keys(gameplay(got), want)}")
        if got.get("model_sha256") != PINS[k]:
            bad.append(f"{lab}: model sha256 {str(got.get('model_sha256'))[:16]} is not the pin {PINS[k][:16]}")
        plat = platform_of(g["file"])
        if canonical(got.get("engine")) != canonical(PLATFORM_ENGINES.get(plat)):
            bad.append(f"{lab}: engine {got.get('engine')} is not the {plat} wheel")
        if canonical(thresholds_of(g["file"])) != canonical(rec.get("thresholds")):
            bad.append(f"{lab}: thresholds {thresholds_of(g['file'])} are not shop25's {rec.get('thresholds')}")
    return bad


def manifest_failures(outs: list[dict], head: str, stage: str, platform: str) -> list[str]:
    """Gate 2 on new outs: manifest at the build head, the right stage, no overrides, one dependency set, identities
    the games', the wheel the platform's."""
    bad, deps = [], set()
    for o in outs:
        m, lab = o["manifest"], o["path"]
        if m.get("git") != head:
            bad.append(f"{lab}: manifest git {m.get('git')} is not the build head {head}")
        if m.get("round27") != stage:
            bad.append(f"{lab}: manifest stage {m.get('round27')!r}, expected {stage!r}")
        if m.get("scorer_overrides") != []:
            bad.append(f"{lab}: scorer overrides {m.get('scorer_overrides')}")
        if canonical(m.get("engine")) != canonical(PLATFORM_ENGINES.get(platform)):
            bad.append(f"{lab}: manifest engine {m.get('engine')} is not the {platform} wheel")
        deps.add(canonical(m.get("deps")))
        for j in o["doc"]["results"]:
            key = f"{j['agent']}|{j['arm']}"
            got = hashlib.sha256(json.dumps(j.get("identity"), sort_keys=True).encode()).hexdigest()
            if (m.get("identities") or {}).get(key) != got:
                bad.append(f"{lab}: {key} identity is not the one its manifest pinned")
    if len(deps) > 1:
        bad.append(f"the outs carry {len(deps)} different dependency sets")
    return bad


def out_complete_failures(o: dict) -> list[str]:
    """Gate 1 per out: its games are exactly its manifest's deals (each once, every agent x arm)."""
    m, bad = o["manifest"], []
    want = (m.get("deals") or {})
    played = collections.Counter((j["agent"], j["arm"], int(r["seed"])) for j in o["doc"]["results"] for r in j["rows"])
    if "lists" in want:
        exp = {(ag, arm, int(d)) for ag, v in want["lists"].items() for d in v for arm in m.get("arms", [])}
        if o["doc"].get("deal_list_sha256") != want.get("list_sha256"):
            bad.append(f"{o['path']}: results deal_list_sha256 is not the manifest's")
    else:
        exp = {(ag, arm, d) for ag in m.get("agents", []) for arm in m.get("arms", [])
               for d in range(int(want.get("offset", 0)), int(want.get("offset", 0)) + int(want.get("n", 0)))}
    if dup := sorted(x for x, n in played.items() if n > 1):
        bad.append(f"{o['path']}: games twice {dup[:5]}")
    if set(played) != exp:
        bad.append(f"{o['path']}: games played differ from the manifest's deals (missing "
                   f"{sorted(exp - set(played))[:5]}, extra {sorted(set(played) - exp)[:5]})")
    return bad


def set_failures(label: str, want: set, got: set) -> list[str]:
    if want == got:
        return []
    return [f"{label}: missing {sorted(want - got)[:8]} ({len(want - got)}), extra {sorted(got - want)[:8]} "
            f"({len(got - want)})"]


def completeness_failures(want: dict[int, list[int]], parsed: dict[int, list[int]] | None, manifested: set,
                          played: set) -> list[str]:
    """Gate 1 for a treatment: the rebuilt set equals the parsed list file, the lists the outs' manifests pinned and
    the games played. A copy with an empty rebuilt list expects nothing."""
    return (set_failures("parsed treatment list vs the rebuilt set", keyset(want), keyset(parsed))
            if parsed is not None else []) + \
        set_failures("treatment manifests' lists vs the rebuilt set", keyset(want), manifested) + \
        set_failures("treatment games played vs the rebuilt set", keyset(want), played)


def falling_ante(game: dict) -> bool:
    ev = [_i(e.get("ante"), 0) for e in game.get("events", [])]
    bl = [_i(b.get("ante"), 0) for b in sorted(game.get("blinds", []), key=lambda b: int(b["blind_no"]))]
    return any(b < a for x in (ev, bl) for a, b in zip(x, x[1:]))


def game_failures(games: dict, k: int, arm: str, deals) -> tuple[list[str], list[str]]:
    """(exits failures, accounting failures) of one copy's games of one arm over `deals` (gates 3 and 7)."""
    job, name = cell(games, k, arm, deals), f"copy {k} {arm}"
    malformed = lambda e: [f"{name}: malformed games, a field the checks read is missing or wrong ({e!r})"]  # noqa: E731
    with scope(antes_of(arm)):
        try:
            acc = c25.rr_accounting_failures(name, job, deals) + s20.lh_scope_failures(name, job, 4) + \
                c25.loophole_failures(name, job)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            acc = malformed(e)
        try:
            ex = c25.exit_failures(name, job, deals)[0]
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            ex = malformed(e)
    for d in deals:
        g = games.get((k, d))
        if g is None:
            continue
        ao = collections.Counter(_i(f.get("ante")) for f in g.get("ao_log", []) if _i(f.get("ante")) in LATE)
        xs = collections.Counter(_i(e.get("ante")) for e in exits78(g))
        if ao != xs:
            ex.append(f"{name} deal {d}: agent exits at Antes 7-8 {dict(xs)}, AO firings there {dict(ao)}")
        if falling_ante(g):
            acc.append(f"{name} deal {d}: the ante falls within the game")
    return ex, acc


def late_steps(game: dict) -> list[dict]:
    """The game's RR firings at Antes 7-8 that take a step (a reroll or a swap), in order."""
    fir = c25.parse_firings(game.get("rr_log", []))[0]
    return [f for f in fir if _i(f["head"].get("ante")) in LATE and
            (f["rerolls"] or _i(f["head"].get("firing_swap_k"), -1) >= 0)]


def rule_event(e: dict) -> bool:
    return e.get("rule") in (rao.RR_LABEL, rao.RULE_LABEL)


def firing_match_failures(lab: str, c: dict, t: dict) -> list[str]:
    """Gate 4 for one pair."""
    bad = []
    cr, tr = c.get("rr_log", []), t.get("rr_log", [])
    early = [x for x in tr if _i(x.get("ante")) in rao.ANTES]
    late = [x for x in tr if _i(x.get("ante")) in LATE]
    if len(early) + len(late) != len(tr) or tr[:len(early)] != early:
        bad.append(f"{lab}: treatment rr_log rows outside Antes 4-8 or a 4-6 row after a 7-8 row")
    if len(cr) != len(early):
        bad.append(f"{lab}: {len(cr)} control rr_log rows, {len(early)} treatment rows at Antes 4-6")
    for i, (x, y) in enumerate(zip(cr, early)):
        if canonical(strip_timing(x)) != canonical(strip_timing(y)):
            bad.append(f"{lab}: Ante 4-6 rr_log row {i + 1} (visit {x.get('visit')}) differs in "
                       f"{sc.differing_keys(strip_timing(x), strip_timing(y))[:8]}")
            break
    return bad


def prefix_failures(lab: str, c: dict, t: dict) -> tuple[list[str], bool]:
    """Gate 5 for one pair; (failures, True when the treatment took a 7-8 step)."""
    bad = []
    ec, et = c.get("events", []), t.get("events", [])
    bc = sorted(c.get("blinds", []), key=lambda b: int(b["blind_no"]))
    bt = sorted(t.get("blinds", []), key=lambda b: int(b["blind_no"]))
    if any(rule_event(e) and _i(e.get("ante")) in LATE for e in ec):
        bad.append(f"{lab}: the control has a rule event at Ante 7-8")
    steps = late_steps(t)
    if not steps:
        if canonical(c25.rule_free(c["row"])) != canonical(c25.rule_free(t["row"])):
            bad.append(f"{lab}: no 7-8 step but the game rows differ in "
                       f"{sc.differing_keys(c25.rule_free(c['row']), c25.rule_free(t['row']))}")
        if canonical(strip_timing(bc)) != canonical(strip_timing(bt)):
            bad.append(f"{lab}: no 7-8 step but the blind rows differ")
        if canonical(strip_timing(ec)) != canonical(strip_timing(et)):
            bad.append(f"{lab}: no 7-8 step but the events differ")
        if int(c["row"].get("steps", -1)) != int(t["row"].get("steps", -2)):
            bad.append(f"{lab}: no 7-8 step but the step counts differ")
        return bad, False
    head = steps[0]["head"]
    eb, b = _i(head.get("events_before"), -1), _i(head.get("blinds_done"), -1)
    first = next((i for i, e in enumerate(et) if rule_event(e) and _i(e.get("ante")) in LATE), None)
    if eb < 0 or first != eb:
        bad.append(f"{lab}: the first rule event at Ante 7-8 is event {first}, the first 7-8 step's events_before {eb}")
    if eb < 0 or len(ec) < eb or len(et) <= eb:
        bad.append(f"{lab}: events before the cut: events_before {eb}, control {len(ec)}, treatment {len(et)}")
        return bad, True
    if canonical(strip_timing(ec[:eb])) != canonical(strip_timing(et[:eb])):
        i = next(i for i, (u, v) in enumerate(zip(ec[:eb], et[:eb])) if canonical(strip_timing(u)) != canonical(strip_timing(v)))
        bad.append(f"{lab}: events differ before the cut (event {i + 1} of {eb})")
    xs, ys = [r for r in bc if int(r["blind_no"]) <= b], [r for r in bt if int(r["blind_no"]) <= b]
    if b < 0 or len(xs) != b or len(ys) != b:
        bad.append(f"{lab}: blind rows through the cut: {len(xs)} control, {len(ys)} treatment, blinds_done {b}")
    elif canonical(strip_timing(xs)) != canonical(strip_timing(ys)):
        bad.append(f"{lab}: blind rows before the cut differ")
    return bad, True


def end_to_end_failures(lab: str, a: dict, b: dict, arm_a: str, arm_b: str) -> list[str]:
    """Gate 6: the row and every stream both arms write, timing keys removed (shop25_check.compare_games)."""
    flags = (a.get("identity") or {}).get("flags") or {}
    streams = sorted(set(c25.expected_streams(arm_a, flags)) | set(c25.expected_streams(arm_b, flags)))
    return c25.compare_games(lab, a, b, streams)


def pair_gates(gates: dict, ctrl: dict, treat: dict, keys, stats: collections.Counter) -> None:
    """Gates 4-6 over the treated pairs `keys`: eligible pairs by firing match and prefix; the others end to end."""
    for k, d in sorted(keys):
        c, t, lab = ctrl[(k, d)], treat.get((k, d)), f"copy {k} deal {d}"
        if t is None:
            continue                                  # gate 1 reports it
        try:
            if eligible(c):
                gates["firing_match"] += firing_match_failures(lab, c, t)
                pb, stepped = prefix_failures(lab, c, t)
                gates["prefix"] += pb
                stats["late_step" if stepped else "no_late_step"] += 1
            else:
                gates["end_to_end"] += end_to_end_failures(lab, c, t, CTRL, TREAT)
                stats["ineligible_checked"] += 1
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            gates["prefix"].append(f"{lab}: pair unreadable ({e!r})")


def arm_gates(gates: dict, games: dict, arm: str, lists: dict[int, list[int]]) -> None:
    for k, deals in sorted(lists.items()):
        if deals:
            ex, acc = game_failures(games, k, arm, deals)
            gates["exits"] += ex
            gates["accounting"] += acc


def status_of(gates: dict) -> str:
    return PASS if not any(gates.values()) else INVALID


def gate_lines(gates: dict) -> list[str]:
    out = []
    for g in GATES:
        out += [f"FAIL [{g}] {x}" for x in gates[g][:20]] + ([f"... {len(gates[g]) - 20} more [{g}]"]
                                                            if len(gates[g]) > 20 else [])
    return out + ["gates: " + ", ".join(f"{g} {'PASS' if not gates[g] else 'FAIL'}" for g in GATES)]


# ------------------------------------------------------------------------------------------------ measures
def exposed(game: dict) -> bool:
    """A rule swap (any k) at a firing at Ante 7-8."""
    return any(e.get("kind") == "eval" and e.get("outcome") == "swap" and _i(e.get("ante")) in LATE
               for e in game.get("rr_log", []))


def filled(ctrl: dict, treat: dict) -> dict:
    """The treatment world: the treatment's game where it played, else the control's (difference 0)."""
    return {key: treat.get(key, g) for key, g in ctrl.items()}


def deal_diff(ctrl: dict, world: dict, copies, deals) -> dict:
    """P: per deal the copy-mean of (treatment world - control) blinds; mean, sd (ddof 1), 95% interval, per copy."""
    xs = [[float(world[(k, d)]["row"]["blinds"]) for d in deals] for k in copies]
    ys = [[float(ctrl[(k, d)]["row"]["blinds"]) for d in deals] for k in copies]
    P = s20.primary(xs, ys)
    for k, c in zip(copies, P["copies"]):
        c["copy"] = k
    d = np.mean([np.asarray(x) - np.asarray(y) for x, y in zip(xs, ys)], axis=0)
    P["nonzero_deals"] = int((d != 0).sum())
    return P


def win_diff(ctrl: dict, world: dict, copies, deals) -> dict:
    xs = [[float(world[(k, d)]["row"]["won"]) for d in deals] for k in copies]
    ys = [[float(ctrl[(k, d)]["row"]["won"]) for d in deals] for k in copies]
    P = s20.primary(xs, ys)
    gl = {str(k): {"gained": sum(1 for d in deals if int(world[(k, d)]["row"]["won"]) > int(ctrl[(k, d)]["row"]["won"])),
                   "lost": sum(1 for d in deals if int(world[(k, d)]["row"]["won"]) < int(ctrl[(k, d)]["row"]["won"]))}
          for k in copies}
    return {"P": P["P"], "lower": P["lower"], "upper": P["upper"], "per_copy": gl}


def arm_world(games: dict) -> dict:
    """Ante 7 / 8 loss shares among games that reach them, Ante 8 boss beaten by boss, money and agent buys at 7-8."""
    reach = collections.Counter()
    lost = collections.Counter()
    boss = collections.defaultdict(lambda: [0, 0])
    money = collections.defaultdict(list)
    for g in games.values():
        r = g["row"]
        top = max([_i(b.get("ante"), 0) for b in g.get("blinds", [])] or [0])
        for a in LATE:
            if top >= a:
                reach[a] += 1
                lost[a] += int(not int(r["won"]) and _i(r.get("ante")) == a)
        for b in g.get("blinds", []):
            if _i(b.get("ante")) == 8 and b.get("slot") == "Boss":
                boss[b.get("blind_key")][0] += 1
                boss[b.get("blind_key")][1] += int(b.get("outcome") == "beaten")
        for v in r.get("visits") or []:
            if _i(v.get("ante")) in LATE:
                money[_i(v["ante"])].append(float(v["dollars_in"]))
    return {"loss_share": {str(a): {"reach": reach[a], "lost": lost[a],
                                    "share": lost[a] / reach[a] if reach[a] else None} for a in LATE},
            "ante8_boss": {kk: {"met": v[0], "beaten": v[1]} for kk, v in sorted(boss.items())},
            "dollars_at_entry": {str(a): {"n": len(v), "mean": float(np.mean(v)) if v else None,
                                          "median": float(np.median(v)) if v else None} for a, v in sorted(money.items())},
            "wins": sum(int(g["row"]["won"]) for g in games.values())}


def rr_late_measures(treat: dict, copies) -> dict:
    """Firings, rerolls, spend, stops by ante; swaps by ante and k; R failures at 7-8; retention of 7-8 buys; seconds."""
    fir_ante, rer_ante, spend_ante = collections.Counter(), collections.Counter(), collections.Counter()
    stops = collections.defaultdict(collections.Counter)
    swaps = collections.Counter()
    late_evals, tracks, secs = [], [], []
    per_copy = {}
    for k in copies:
        per_copy[str(k)] = {"played": 0, "exposed": 0, "rerolled_late": 0}
    for (k, d), g in treat.items():
        pc = per_copy[str(k)]
        pc["played"] += 1
        pc["exposed"] += int(exposed(g))
        for f in c25.parse_firings(g.get("rr_log", []))[0]:
            a = _i(f["head"].get("ante"))
            fir_ante[a] += 1
            rer_ante[a] += len(f["rerolls"])
            spend_ante[a] += sum(_i(x.get("price"), 0) for x in f["rerolls"])
            stops[a][f["head"].get("firing_stop")] += 1
            if (sk := _i(f["head"].get("firing_swap_k"), -1)) >= 0:
                swaps[f"{a}|{'k0' if sk == 0 else 'k>=1'}"] += 1
            if a in LATE:
                late_evals += f["evals"]
                secs.append(sum(float(x.get("seconds") or 0.0) for x in f["rows"]))
                pc["rerolled_late"] += int(bool(f["rerolls"]))
        tracks += [t for t in g.get("rr_track", []) if _i(t.get("ante")) in LATE]
    return {"per_copy": per_copy, "firings_by_ante": dict(sorted(fir_ante.items())),
            "rerolls_by_ante": dict(sorted(rer_ante.items())), "spend_by_ante": dict(sorted(spend_ante.items())),
            "stops_by_ante": {str(a): dict(c) for a, c in sorted(stops.items())}, "swaps_by_ante_k": dict(sorted(swaps.items())),
            "late_failure": c21.failure_rate(late_evals), "late_retention": c21.retention(tracks),
            "seconds_per_late_firing": float(np.mean(secs)) if secs else None,
            "predicted_r_late": c25._q([float(e["r"]) for e in late_evals if e.get("outcome") == "swap"])}  # noqa: SLF001


def measures(ctrl: dict, treat: dict, copies, deals) -> dict:
    world = filled(ctrl, treat)
    return {"P": deal_diff(ctrl, world, copies, deals), "wins": win_diff(ctrl, world, copies, deals),
            "rr78": rr_late_measures(treat, copies),
            "arms": {CTRL: arm_world(ctrl), TREAT: arm_world(world)},
            "failure_by_arm": {CTRL: c21.failure_rate([e for g in ctrl.values() for e in g.get("rr_log", [])
                                                       if e.get("kind") == "eval"]),
                               TREAT: c21.failure_rate([e for g in world.values() for e in g.get("rr_log", [])
                                                        if e.get("kind") == "eval"])}}


def stop_rules(M: dict, n_ab: int) -> dict:
    """S1-S6 on valid Stage A evidence (plan section 4); S5 from the sizing."""
    pc = M["rr78"]["per_copy"]
    ex = {k: v["exposed"] for k, v in pc.items()}
    fr, ret, P = M["rr78"]["late_failure"], M["rr78"]["late_retention"], M["P"]
    gated = ret["eligible1"] >= UNDONE_MIN
    return {"S1_exposure": {"pooled": sum(ex.values()), "need_pooled": S1_POOLED, "copies": ex, "need_copy": S1_COPY,
                            "fired": sum(ex.values()) < S1_POOLED or any(v < S1_COPY for v in ex.values())},
            "S2_scorer": {**fr, "applicable": fr["attempts"] > 0,
                          "fired": fr["attempts"] > 0 and fr["failures"] > FAIL_MAX * fr["attempts"]},
            "S3_undone": {"applicable": gated, "eligible": ret["eligible1"], "sold_within_1": ret["sold1"],
                          "by": ret["by"], "fired": gated and 2 * ret["sold1"] >= ret["eligible1"]},
            "S4_harm": {"upper": P["upper"], "fired": P["upper"] < 0},
            "S5_size": {"N": n_ab, "max": N_MAX, "fired": n_ab > N_MAX},
            "S6_futility": {"upper": P["upper"], "bound": FUTILITY, "fired": P["upper"] < FUTILITY}}


def sizing(s_a: float) -> dict:
    s_plan = S_MARGIN * s_a
    raw = math.ceil(N_COEF * s_plan ** 2 / TARGET ** 2 - 1e-9)      # 1e-9: float noise at an exact integer
    n = max(N_MIN, -(-raw // N_STEP) * N_STEP)
    return {"s_A": s_a, "s_plan": s_plan, "n_raw": raw, "N": n,
            "status": SIZED if n <= N_COUNCIL else (COUNCIL if n <= N_MAX else STOP)}


def exposure_floor(min_a: int, n: int) -> int:
    return -(-min_a * n // 2500)


# ------------------------------------------------------------------------------------------------ commands
def cmd_pin_archive(a) -> int:
    archive = Path(a.archive).expanduser()
    known = {p: sha for sha, p in read_pins(archive / "sha256.txt")}
    if a.set == "stageA":
        vb = json.loads(SHOP25_VB.read_text())
        want = []
        for r in vb["results"]:
            parts = Path(r["path"]).parts
            p = "/".join(parts[parts.index("shop25") + 1:])
            want.append((p, r["sha256"]))
    else:
        want = [(p, known.get(p)) for p in SMOKE_ARCHIVE]
    bad, lines = [], []
    for p, sha in want:
        f = archive / p
        got = sha256_file(f) if f.exists() else None
        if not (sha and got == sha == known.get(p)):
            bad.append(f"{p}: file {got}, recorded {sha}, archive list {known.get(p)}")
        lines.append(f"{sha}  {p}\n")
    if bad or (a.set == "stageA" and len(want) != 26):
        print("\n".join(bad + [f"pin-archive: FAIL ({len(want)} files; nothing written)"]))
        return 1
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(lines))
    print(f"pin-archive {a.set}: {len(lines)} files -> {rel(out)} sha256 {sha256_file(out)}")
    return 0


def archive_control(pins, archive) -> tuple[dict, list[str], dict, dict]:
    jobs, th, _ = load_archive(pins, Path(archive).expanduser())
    ctrl, bad = games_of(jobs, CTRL)
    return ctrl, bad, th, chunk_platforms()


def cmd_lists_a(a) -> int:
    ctrl, bad, _, _ = archive_control(a.pins, a.archive)
    bad += set_failures("archive LH2RRAOa4 games", {(k, d) for k in COPIES for d in STAGE_A}, set(ctrl))
    if bad:
        print("\n".join(bad + ["lists-a: FAIL (nothing written)"]))
        return 1
    el = {(k, d) for k in COPIES for d in STAGE_A if eligible(ctrl[(k, d)])}
    facts = {(int(r["copy"]), int(r["deal"])) for r in csv.DictReader(open(STAGE_A_PAIRS), delimiter="\t")}
    if el != facts:
        print("\n".join(set_failures("eligible pairs vs stageA_pairs.tsv", facts, el) + ["lists-a: FAIL"]))
        return 1
    treat, rerun = expected_treatment(ctrl, COPIES, STAGE_A, "A"), rerun_sample(ctrl)
    od = resolve(a.out_dir)
    od.mkdir(parents=True, exist_ok=True)
    for name, lists in (("stageA_treatment.txt", treat), ("stageA_rerun.txt", rerun)):
        (od / name).write_text(list_text(lists))
        print(f"{rel(od / name)}: {sum(len(v) for v in lists.values())} pairs "
              f"({', '.join(f'copy {k} {len(v)}' for k, v in lists.items())}); sha256 {sha256_file(od / name)}")
    n_hi = sum(1 for k in COPIES for d in treat[k] if not eligible(ctrl[(k, d)]) and int(ctrl[(k, d)]["row"]["blinds"]) >= 18)
    print(f"eligible {len(el)} ({', '.join(f'copy {k} {sum(1 for x in el if x[0] == k)}' for k in COPIES)}); "
          f"eligible with blinds < 18: {eligible_below_18(ctrl)}; ineligible with blinds >= 18: {n_hi}; skip sample {sum(len(v) for v in treat.values()) - len(el) - n_hi}")
    return 0


def control_checks(outs: list[dict], deals, copies, head: str, stage: str, platform: str) -> tuple[dict, dict]:
    """(control games, gates) of a Round 27 control (Stage B chunk or smoke): complete, pins, manifest, exits,
    accounting."""
    gates = new_gates()
    ctrl, gates["complete"] = games_of(out_jobs(outs), CTRL)
    for o in outs:
        gates["complete"] += out_complete_failures(o)
        if other := {(j["agent"], j["arm"]) for j in o["doc"]["results"] if j["arm"] != CTRL}:
            gates["complete"].append(f"{o['path']}: other jobs {sorted(other)}")
    gates["complete"] += set_failures("control games", {(k, d) for k in copies for d in deals}, set(ctrl))
    th = {o["path"]: o["doc"].get("thresholds") for o in outs}
    gates["pins"] += pin_failures(ctrl, CTRL, lambda f: platform, th.get) + manifest_failures(outs, head, stage, platform)
    if not gates["complete"]:
        arm_gates(gates, ctrl, CTRL, {k: list(deals) for k in copies})
    return ctrl, gates


def cmd_lists_b(a) -> int:
    deals = range(a.deals[0], a.deals[0] + a.deals[1])
    if a.stage == "B" and not (deals.start >= STAGE_B.start and deals[-1] <= STAGE_B[-1]):
        raise Refused(f"--deals {deals.start}+{len(deals)} is outside Stage B {STAGE_B.start}-{STAGE_B[-1]}")
    outs = [read_out(x) for x in a.control]
    ctrl, gates = control_checks(outs, deals, tuple(a.copies), a.build_head, "B" if a.stage == "B" else "",
                                 a.platform)
    lines = gate_lines(gates)
    if status_of(gates) != PASS:
        print("\n".join(lines + ["lists-b: INVALID control (no list written)"]))
        return 1
    lists = expected_treatment(ctrl, tuple(a.copies), deals, "B")
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(list_text(lists))
    print("\n".join(lines + [f"eligible pairs with blinds < 18: {eligible_below_18(ctrl)}",
                             f"lists-b {a.stage} {deals.start}+{len(deals)}: "
                             f"{', '.join(f'copy {k} {len(v)} pairs' for k, v in lists.items())} -> {rel(out)} "
                             f"sha256 {sha256_file(out)}"]))
    return 0


def treatment_checks(outs: list[dict], ctrl: dict, want: dict[int, list[int]], parsed: dict[int, list[int]] | None,
                     head: str, stage: str, platform: str, gates: dict, stats) -> dict:
    """Gates 1-7 for the treatment outs against `want` (the rebuilt set) and `parsed` (the list file)."""
    treat, gates_dup = games_of(out_jobs(outs), TREAT)
    gates["complete"] += gates_dup
    for o in outs:
        gates["complete"] += out_complete_failures(o)
        if other := {(j["agent"], j["arm"]) for j in o["doc"]["results"] if j["arm"] != TREAT}:
            gates["complete"].append(f"{o['path']}: other jobs {sorted(other)}")
    manifested = {(copy_of(ag), int(d)) for o in outs for ag, v in ((o["manifest"].get("deals") or {}).get("lists") or {}).items()
                  for d in v}
    gates["complete"] += completeness_failures(want, parsed, manifested, set(treat))
    th = {o["path"]: o["doc"].get("thresholds") for o in outs}
    gates["pins"] += pin_failures(treat, TREAT, lambda f: platform, th.get) + manifest_failures(outs, head, stage, platform)
    arm_gates(gates, treat, TREAT, {k: [d for d in v if (k, d) in treat] for k, v in want.items()})
    pair_gates(gates, ctrl, treat, keyset(want) & set(treat), stats)
    return treat


def cmd_stage_a(a) -> int:
    gates, stats = new_gates(), collections.Counter()
    ctrl, gates["complete"], th, plat = archive_control(a.pins, a.archive)
    gates["complete"] += set_failures("archive control games", {(k, d) for k in COPIES for d in STAGE_A}, set(ctrl))
    if gates["complete"]:
        print("\n".join(gate_lines(gates) + [f"stage-a: {INVALID}"]))
        return 1
    plat_of = lambda f: plat.get(str(Path(f).parent))  # noqa: E731
    gates["pins"] += pin_failures(ctrl, CTRL, plat_of, th.get)
    arm_gates(gates, ctrl, CTRL, {k: list(STAGE_A) for k in COPIES})
    want, rer = expected_treatment(ctrl, COPIES, STAGE_A, "A"), rerun_sample(ctrl)
    parsed_t, sha_t = parse_list(a.treatment_list)
    parsed_r, sha_r = parse_list(a.rerun_list)
    touts, routs = [read_out(x) for x in a.treatment], [read_out(x) for x in a.rerun]
    for o in touts:
        if (o["manifest"].get("deals") or {}).get("file_sha256") != sha_t:
            gates["complete"].append(f"{o['path']}: played a list file other than {a.treatment_list} ({sha_t[:16]})")
    treat = treatment_checks(touts, ctrl, want, parsed_t, a.build_head, "A", a.platform, gates, stats)
    rr_games, dup = games_of(out_jobs(routs), CTRL)
    gates["complete"] += dup
    for o in routs:
        gates["complete"] += out_complete_failures(o)
        if (o["manifest"].get("deals") or {}).get("file_sha256") != sha_r:
            gates["complete"].append(f"{o['path']}: played a list file other than {a.rerun_list} ({sha_r[:16]})")
    gates["complete"] += set_failures("parsed rerun list vs the rebuilt sample", keyset(rer), keyset(parsed_r))
    gates["complete"] += set_failures("rerun games vs the rebuilt sample", keyset(rer), set(rr_games))
    rth = {o["path"]: o["doc"].get("thresholds") for o in routs}
    gates["pins"] += pin_failures(rr_games, CTRL, lambda f: a.platform, rth.get) + \
        manifest_failures(routs, a.build_head, "A", a.platform)
    if len({canonical(o["manifest"].get("deps")) for o in touts + routs}) > 1:
        gates["pins"].append("treatment and rerun outs carry different dependency sets")
    for key in sorted(set(rr_games) & keyset(rer)):
        gates["end_to_end"] += end_to_end_failures(f"rerun copy {key[0]} deal {key[1]}", ctrl[key], rr_games[key], CTRL, CTRL)
    status = status_of(gates)
    R = {"tool": "round27_check stage-a", "status": status, "gates": {g: not v for g, v in gates.items()},
         "gate_failures": gates, "pair_stats": dict(stats), "lists": {"treatment": sha_t, "rerun": sha_r},
         "eligible_below_18": eligible_below_18(ctrl),
         "inputs": {"pins": sha256_file(resolve(a.pins)), "treatment": [o["sha256"] for o in touts],
                    "rerun": [o["sha256"] for o in routs]}}
    lines = gate_lines(gates)
    if status == PASS:
        M = measures(ctrl, treat, COPIES, list(STAGE_A))
        sz = sizing(M["P"]["sd"])
        rules = stop_rules(M, sz["N"])
        fired = [n for n, r in rules.items() if r["fired"]]
        min_a = min(v["exposed"] for v in M["rr78"]["per_copy"].values())
        secs = {"control": a.control_seconds or float(np.mean([g["seconds_per_game"] for g in rr_games.values()])),
                "treatment": a.treatment_seconds or float(np.mean([g["seconds_per_game"] for g in treat.values()])),
                "skip": a.skip_seconds or float(np.mean([g["seconds_per_game"] for g in treat.values()]))}
        el_share = len([1 for k, d in keyset(want) if eligible(ctrl[(k, d)]) or int(ctrl[(k, d)]["row"]["blinds"]) >= 18]) / len(STAGE_A)
        skip_b = sum(1 for k in COPIES for d in STAGE_A if not eligible(ctrl[(k, d)]) and
                     int(ctrl[(k, d)]["row"]["blinds"]) in SKIP_BLINDS and int(h("r27skipB", k, d), 16) % 10 == 0) / len(STAGE_A)
        per_deal = (3 * secs["control"] + el_share * secs["treatment"] + skip_b * secs["skip"]) * WALL / W_MAC
        rec = {"tool": SIZING_TOOL, **sz, "status": STOP if fired else sz["status"], "stops_fired": fired,
               "min_A_count": min_a, "exposure_floor": exposure_floor(min_a, sz["N"]),
               "deals": [STAGE_B.start, STAGE_B.start + sz["N"]], "seconds_per_game": secs,
               "treatment_games_per_deal": el_share, "skip_games_per_deal": skip_b,
               "projected_hours": round(sz["N"] * per_deal / 3600, 2), "readout_inputs": R["inputs"]}
        R.update(measures=M, stop_rules=rules, stops_fired=fired, sizing=rec)
        if a.sizing_out:
            p = resolve(a.sizing_out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(s10.text_json(rec))
            lines.append(f"sizing record -> {rel(p)} sha256 {sha256_file(p)}")
        P = M["P"]
        lines += [f"D_A {P['P']:+.4f} [{P['lower']:+.4f}, {P['upper']:+.4f}] sd {P['sd']:.4f}, non-zero deals "
                  f"{P['nonzero_deals']}; per copy " + ", ".join(f"{c['copy']}: {c['d']:+.4f}" for c in P["copies"]),
                  f"exposed games per copy {({k: v['exposed'] for k, v in M['rr78']['per_copy'].items()})}",
                  "stops: " + ", ".join(f"{n} {'FIRED' if r['fired'] else 'no'}" for n, r in rules.items()),
                  f"sizing: s_A {sz['s_A']:.4f}, N {sz['N']} ({rec['status']}), exposure floor {rec['exposure_floor']}, "
                  f"about {rec['projected_hours']} h"]
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json(R))
    print("\n".join(lines + [f"stage-a: {status if status != PASS else (STOP if R['stops_fired'] else PASS)} -> {rel(out)}"]))
    return 0 if status == PASS else 1


def read_schedule(path) -> list[dict]:
    rows = list(csv.DictReader(open(resolve(path)), delimiter="\t"))
    cols = ("chunk", "start", "n", "machine", "control_out", "treatment_out", "list_sha256", "status")
    if not rows or any(c not in rows[0] for c in cols):
        raise Refused(f"{path}: columns {cols} needed")
    if bad := [r["status"] for r in rows if r["status"] not in (*COUNTED, *NOT_COUNTED)]:
        raise Refused(f"{path}: unknown status words {bad}")
    return [r for r in rows if r["status"] in COUNTED]


def verdict(valid: bool, lower: float, upper: float, exposed_ok: bool) -> str:
    if not valid:
        return INVALID
    if upper < 0:
        return HURTS
    if lower > 0:
        return HELPS if exposed_ok else NEX
    return NMR


def route(v: str, upper: float) -> str:
    if v == HURTS or (v == NMR and upper < TARGET):
        return ROUTES["LOW"]
    return ROUTES[v]


def check_chunk(r: dict, head: str, stats: collections.Counter) -> tuple[dict, dict, dict]:
    """(control games, treatment games, gates) of one schedule row: the chunk's control, the treatment set rebuilt from
    it, the treatment out ('-': none, valid only when the set is empty), the list hash, one machine and head."""
    cd = range(int(r["start"]), int(r["start"]) + int(r["n"]))
    co = read_out(r["control_out"])
    c, g = control_checks([co], cd, COPIES, head, "B", r["machine"])
    want = expected_treatment(c, COPIES, cd, "B") if not g["complete"] else {}
    if r["treatment_out"] == "-":
        if keyset(want):
            g["complete"].append(f"no treatment out but {len(keyset(want))} pairs to play")
        return c, {}, g
    to = read_out(r["treatment_out"])
    if (to["manifest"].get("deals") or {}).get("file_sha256") != r["list_sha256"]:
        g["complete"].append("treatment list sha256 is not the schedule's")
    parsed = {copy_of(ag): [int(x) for x in v] for ag, v in ((to["manifest"].get("deals") or {}).get("lists") or {}).items()}
    t = treatment_checks([to], c, want, {k: parsed.get(k, []) for k in COPIES}, head, "B", r["machine"], g, stats)
    if canonical(to["manifest"].get("deps")) != canonical(co["manifest"].get("deps")):
        g["pins"].append("control and treatment dependency sets differ")
    return c, t, g


def cmd_chunk(a) -> int:
    """One finished Stage B chunk, validity only (plan section 3, no interim looks): gates and counts, no outcome."""
    r = {"chunk": a.chunk, "start": a.deals[0], "n": a.deals[1], "machine": a.machine, "control_out": a.control,
         "treatment_out": a.treatment, "list_sha256": a.list_sha256}
    if not (STAGE_B.start <= int(r["start"]) and int(r["start"]) + int(r["n"]) - 1 <= STAGE_B[-1]):
        raise Refused(f"--deals {r['start']}+{r['n']} is outside Stage B")
    c, t, g = check_chunk(r, a.build_head, collections.Counter())
    st = status_of(g)
    print("\n".join(gate_lines(g) + [f"chunk {a.chunk}: control games {len(c)}, treatment games {len(t)}; {st}"]))
    return 0 if st == PASS else 1


def cmd_stage_b(a) -> int:
    sz, _ = s10.load_doc(resolve(a.sizing), SIZING_TOOL)
    if sz.get("status") not in (SIZED, COUNCIL):
        raise Refused(f"the sizing record's status is {sz.get('status')}: no Stage B")
    if sz["status"] == COUNCIL and not a.council_confirmed:
        raise Refused("N > 1500: the council's confirmation must be logged first (--council-confirmed)")
    deals = range(STAGE_B.start, STAGE_B.start + int(sz["N"]))
    rows = sorted(read_schedule(a.schedule), key=lambda r: int(r["start"]))
    gates, stats = new_gates(), collections.Counter()
    tiles = [d for r in rows for d in range(int(r["start"]), int(r["start"]) + int(r["n"]))]
    if tiles != list(deals):
        gates["complete"].append(f"counted chunks tile {len(tiles)} deals, not {deals.start}+{len(deals)} once each")
    ctrl, treat = {}, {}
    for r in rows:
        c, t, g = check_chunk(r, a.build_head, stats)
        for x in GATES:
            gates[x] += [f"chunk {r['chunk']}: {m}" for m in g[x]]
        ctrl.update(c)
        treat.update(t)
    status = status_of(gates)
    R = {"tool": "round27_check stage-b", "status": status, "gates": {g: not v for g, v in gates.items()},
         "gate_failures": gates, "pair_stats": dict(stats), "N": len(deals), "sizing": sz,
         "eligible_below_18": eligible_below_18(ctrl)}
    lines = gate_lines(gates)
    if status == PASS:
        M = measures(ctrl, treat, COPIES, list(deals))
        P = M["P"]
        floor = int(sz["exposure_floor"])
        ex = {k: v["exposed"] for k, v in M["rr78"]["per_copy"].items()}
        v = verdict(True, P["lower"], P["upper"], all(x >= floor for x in ex.values()))
        R.update(measures=M, verdict=v, route=route(v, P["upper"]), exposure_floor=floor,
                 planned_half_width=Z95 * float(sz["s_plan"]) / math.sqrt(len(deals)),
                 achieved_half_width=(P["upper"] - P["lower"]) / 2)
        lines += [f"P {P['P']:+.4f} [{P['lower']:+.4f}, {P['upper']:+.4f}]; sd {P['sd']:.4f}; non-zero deals "
                  f"{P['nonzero_deals']}; half-width planned {R['planned_half_width']:.4f}, achieved "
                  f"{R['achieved_half_width']:.4f}",
                  "per copy " + ", ".join(f"{c['copy']}: {c['d']:+.4f} +/- {c['h']:.4f}" for c in P["copies"]),
                  f"exposed games per copy {ex} (floor {floor}); wins {M['wins']}",
                  f"verdict: {v}; route: {R['route']}"]
    else:
        R.update(verdict=INVALID, route=ROUTES[INVALID])
        lines.append(f"verdict: {INVALID}")
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json(R))
    print("\n".join(lines + [f"stage-b -> {rel(out)}"]))
    return 0 if status == PASS else 1


def coverage(treat: dict) -> dict:
    """Late reroll followed by an R evaluation with a scoring attempt; executed late swaps."""
    att = sw = 0
    for g in treat.values():
        lg = [e for e in g.get("rr_log", []) if _i(e.get("ante")) in LATE]
        att += sum(1 for x, y in zip(lg, lg[1:]) if x.get("kind") == "reroll" and y.get("kind") == "eval" and
                   (_i(y.get("current_attempt"), 0) == 1 or _i(y.get("preflight_attempts"), 0) > 0))
        sw += sum(1 for e in lg if e.get("kind") == "eval" and e.get("outcome") == "swap")
    return {"late_reroll_then_scoring": att, "late_swaps": sw, "covered": att >= 1 and sw >= 1}


def cmd_smoke(a) -> int:
    jobs, _, _ = load_archive(a.pins, Path(a.archive).expanduser())
    arch, dup = games_of(jobs, CTRL)
    co, to = read_out(a.control), read_out(a.treatment)
    ctrl, gates = control_checks([co], SMOKE, (1,), a.build_head, "", a.platform)
    gates["complete"] += dup
    for d in SMOKE:
        if (1, d) not in arch:
            gates["complete"].append(f"archived smoke record for deal {d} missing")
        elif (1, d) in ctrl:
            gates["end_to_end"] += end_to_end_failures(f"smoke control deal {d} vs shop25's record", arch[(1, d)],
                                                       ctrl[(1, d)], CTRL, CTRL)
    stats = collections.Counter()
    want = expected_treatment(ctrl, (1,), SMOKE, "B") if not gates["complete"] else {1: []}
    parsed = {copy_of(ag): [int(x) for x in v] for ag, v in to["manifest"]["deals"]["lists"].items()}
    treat = treatment_checks([to], ctrl, want, {1: parsed.get(1, [])}, a.build_head, "", a.platform, gates, stats)
    cov = coverage(treat)
    status = status_of(gates)
    doc = {"tool": "round27_check smoke", "status": status, "gate_failures": gates, "pair_stats": dict(stats),
           "list": want, "coverage": cov,
           "seconds_per_game": {CTRL: float(np.mean([g["seconds_per_game"] for g in ctrl.values()] or [0])),
                                TREAT: float(np.mean([g["seconds_per_game"] for g in treat.values()] or [0]))}}
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json(doc))
    print("\n".join(gate_lines(gates) + [f"list {want}; pairs {dict(stats)}; coverage {cov}; seconds per game "
                                         f"{doc['seconds_per_game']}",
                                         f"smoke: {status}{'' if cov['covered'] else ' (coverage MISSING: supplement)'}"
                                         f" -> {rel(out)}"]))
    return 0 if status == PASS and cov["covered"] else 1


def cmd_identity(a) -> int:
    """Plan section 6: Linux vs Mac on 968000-968019 (copy s1, both arms; --supplement: 968020-968059 treatment only),
    every game and stream equal without timing keys, in results and checkpoints; coverage as the smoke's."""
    req = {(agent(1), arm, d) for d in IDENTITY for arm in (CTRL, TREAT)}
    if a.supplement:
        req |= {(agent(1), TREAT, d) for d in SUPPLEMENT}
    bad, src = [], {}
    for side, folders in (("a", a.a), ("b", a.b)):
        docs, cks = [], []
        for f in folders:
            o = read_out(f)
            docs.append(o["doc"])
            cks += o["ckpt"]
        games, idents, _ = c25._side_games(docs)  # noqa: SLF001
        src[f"results {side}"] = games
        lines = collections.defaultdict(list)
        for key, line in c25._ckpt_lines(cks):  # noqa: SLF001
            lines[key].append(line)
        src[f"ckpt {side}"] = lines
        for ka, ids in idents.items():
            if any(c22.engine_platform((i or {}).get("engine")) is None for i in ids):
                bad.append(f"{ka} side {side}: engine is not a platform identity")
    for nm, s in src.items():
        bad += [f"{nm}: {key} present {len(s.get(key, []))} times" for key in sorted(req) if len(s.get(key, [])) != 1]
        if extra := sorted(set(s) - req):
            bad.append(f"{nm}: unexpected games {extra[:5]}")
    treat = {}
    for key in sorted(req):
        ag, arm, d = key
        for kind in ("results", "ckpt"):
            x, y = src[f"{kind} a"].get(key, []), src[f"{kind} b"].get(key, [])
            if len(x) == 1 and len(y) == 1:
                flags = ((x[0].get("identity") or {}).get("flags")) or {}
                b0 = c25.compare_games(f"{ag} {arm} deal {d} ({kind})", x[0], y[0], c25.expected_streams(arm, flags))
                bad += b0
                if kind == "results" and arm == TREAT and not b0:
                    treat[(1, d)] = x[0]
    cov = coverage(treat)
    if not cov["covered"]:
        bad.append("coverage missing: no matched late reroll followed by a scoring attempt, or no matched late swap")
    doc = {"tool": "round27_check identity", "pass": not bad, "failures": bad, "coverage": cov,
           "required": len(req), "supplement": a.supplement}
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json(doc))
    print("\n".join([f"FAIL {x}" for x in bad[:30]] + [f"identity: {'PASS' if not bad else 'FAIL'}; coverage {cov}"]))
    return 0 if not bad else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("pin-archive")
    x.add_argument("--set", choices=("stageA", "smoke"), required=True)
    x.add_argument("--archive", required=True)
    x.add_argument("--out", required=True)
    x = sub.add_parser("lists-a")
    x.add_argument("--pins", required=True)
    x.add_argument("--archive", required=True)
    x.add_argument("--out-dir", required=True)
    x = sub.add_parser("lists-b")
    x.add_argument("--stage", choices=("B", "smoke"), required=True)
    x.add_argument("--control", nargs="+", required=True)
    x.add_argument("--deals", nargs=2, type=int, required=True, metavar=("START", "N"))
    x.add_argument("--copies", nargs="+", type=int, default=list(COPIES))
    x.add_argument("--build-head", required=True)
    x.add_argument("--platform", choices=tuple(PLATFORM_ENGINES), default="mac")
    x.add_argument("--out", required=True)
    x = sub.add_parser("stage-a")
    for f in ("--pins", "--archive", "--treatment-list", "--rerun-list", "--build-head", "--out"):
        x.add_argument(f, required=True)
    x.add_argument("--treatment", nargs="+", required=True)
    x.add_argument("--rerun", nargs="+", required=True)
    x.add_argument("--sizing-out", default=None)
    x.add_argument("--platform", choices=tuple(PLATFORM_ENGINES), default="mac")
    for f in ("--control-seconds", "--treatment-seconds", "--skip-seconds"):
        x.add_argument(f, type=float, default=None)
    x = sub.add_parser("stage-b")
    for f in ("--schedule", "--sizing", "--build-head", "--out"):
        x.add_argument(f, required=True)
    x.add_argument("--council-confirmed", default=None)
    x = sub.add_parser("chunk")
    for f in ("--chunk", "--control", "--treatment", "--list-sha256", "--build-head"):
        x.add_argument(f, required=True)
    x.add_argument("--deals", nargs=2, type=int, required=True, metavar=("START", "N"))
    x.add_argument("--machine", choices=tuple(PLATFORM_ENGINES), default="mac")
    x = sub.add_parser("smoke")
    for f in ("--pins", "--archive", "--control", "--treatment", "--build-head", "--out"):
        x.add_argument(f, required=True)
    x.add_argument("--platform", choices=tuple(PLATFORM_ENGINES), default="mac")
    x = sub.add_parser("identity")
    x.add_argument("--a", nargs="+", required=True)
    x.add_argument("--b", nargs="+", required=True)
    x.add_argument("--out", required=True)
    x.add_argument("--supplement", action="store_true")
    a = p.parse_args(argv)
    cmd = {"pin-archive": cmd_pin_archive, "lists-a": cmd_lists_a, "lists-b": cmd_lists_b, "stage-a": cmd_stage_a,
           "stage-b": cmd_stage_b, "chunk": cmd_chunk, "smoke": cmd_smoke, "identity": cmd_identity}[a.cmd]
    try:
        return cmd(a)
    except Refused as e:
        print("REFUSED: " + "; ".join(e.reasons))
        return 2


if __name__ == "__main__":
    sys.exit(main())
