"""Round 28 (notes/decisions/rust_port/round28_plan.md, frozen 21 Nov 2026, sha256 03109dea): rule B1
(replacement_rule.fire_b1), arm LH2RR78B1AOa4 against its RR78 control LH2RR78AOa4, on the fixed shop13c finals (+ov2).
The pool and lists, the smoke checks, the Stage 1a identity gate, the evidence gates, the pilot readout and sizing
record, Stage 2's lists and readout. Plays nothing, never calls git, not on the play path. Built on round27_check and
shop25_check (their per-game checks, `TIMING_KEYS`, the gameplay identity projection).

    round28_check.py lists-1     --out DIR [--archive DIR]
    round28_check.py smoke1      --pins FILE --run OUT --build-head SHA --out SMOKE1.json [--archive DIR]
    round28_check.py smoke2      --control OUT [..] --treatment OUT [..] [--supplement] --build-head SHA
                                 --out SMOKE2.json [--route smoke|stage2] [--platform linux|mac]
                                 [--smoke1-receipt FILE --smoke1-receipt-sha256 SHA]   (route smoke)
                                 [--sizing FILE --sizing-sha256 SHA] [--amendment FILE --amendment-sha256 SHA]
    round28_check.py identity-1a --pins FILE --list FILE --rerun OUT [..] --build-head SHA --out ID.json [--archive DIR]
    round28_check.py chunk       --arm control|b1 --outs OUT [..] (--list FILE | --deals START N [--copies K ..])
                                 --route stage1|stage2|smoke --build-head SHA [--platform linux|mac]
    round28_check.py stage1      --pins FILE --list FILE --rerun OUT [..] --b1 OUT [..] --build-head SHA [--archive DIR]
    round28_check.py lists-2     --control OUT --deals START N --sizing FILE --sizing-sha256 SHA --build-head SHA
                                 --out FILE [--platform mac|linux] [--amendment FILE --amendment-sha256 SHA]
                                 [--stage2-smoke-receipt FILE --stage2-smoke-receipt-sha256 SHA]   (a measured chunk)
    round28_check.py stage2      --schedule chunks.tsv --sizing FILE --sizing-sha256 SHA --build-head SHA
                                 [--amendment FILE --amendment-sha256 SHA]
    round28_check.py panel       --panel OUT --verdict FILE --verdict-sha256 SHA --build-head SHA --out PANEL.json
                                 [--platform mac|linux]

**Official readouts (SHOULD-FIX).** `stage1` writes `stage1_readout.json` and `sizing.json`, `stage2` writes
`stage2_readout.json`, each at a fixed destination in OFFICIAL_DIR (~/personal_projects/balatro_rl/jobs/round28/out),
created once and only on PASS; an existing one refuses the run. A gate failure (or Stage 2's scorer ceiling) writes a
stamped file under OFFICIAL_DIR/diagnosis/ and exits 1. Every other command refuses those three paths as its `--out`
(Sol r2 should-fix).

**Gate receipts (Sol code review MUST-FIX 1).** On PASS, `smoke1`, `smoke2` (with coverage), `identity-1a` and the
Stage 2 smoke (`smoke2 --route stage2`) write a receipt beside their report (`X.json` -> `X.receipt.json`, created
once): gate, PASS, build head, the hash it binds (the Stage 1 list, the sizing record), the outs and their sha256.
**Smoke 1 and smoke 2 are the Linux cross-machine smoke (Sol r2 finding 1):** both refuse `--platform mac`; the smoke1
receipt binds the platform and its out's results sha256, and smoke 2 (`--route smoke`) needs that receipt
(`--smoke1-receipt`, `--smoke1-receipt-sha256`) and its 20 original control games from that very out.
rust_shop_panel's Round 28 precheck takes it by path and logged sha256 (`--round28-receipt`, `--receipt-sha256`):
smoke1 before B1 on smoke deals, smoke2 before Stage 1a, identity-1a (same list) before Stage 1b, stage2-smoke (same
sizing record) before a measured Stage 2 chunk. Smoke checks use the exact pair sets: smoke 2 is s1 on
963000-963019, with `--supplement` also s2 and s3 on 963020-963059; the Stage 2 smoke is s1 on 976200-976219.
**Stage 2 (MUST-FIX 2):** the sizing record is read once and must hash to the logged `--sizing-sha256`, which every
contributing out's manifest must name; N and N_run are checked by rust_shop_panel.round28_n_run; the counted chunks are
exactly the aligned 50-deal partition; the Mac only, Linux with a logged amendment (JSON with
`"round28_stage2_linux": true`, by path and sha256). **Measured chunks (Sol r2 finding 2):** `lists-2` on a measured
chunk needs the Stage 2 smoke receipt its control was launched under and, after validating the control, writes a
`stage2-chunk` receipt beside the list (head, machine, sizing hash, chunk start, control results hash, list hash);
the chunk's B1 launch needs it. An empty list is a completed control-only chunk (no B1 launch).

**Pool (plan section 4).** Every exit-23 firing (the `rr_log` firing with blinds_done 23 at Ante 8) whose
`firing_stop` is `floor`, in the pinned Round 27 LH2RR78AOa4 outs (`archive/round27/from_mac/{B01..B12,stageA}_treatment
/results.json`); it must equal `round28/facts/floor_stops.tsv` + `floor_stops_stageA.tsv`. **Skip pairs:** every
exit-23 `illegal` stop, plus per copy the first 10 other exit-23 non-trigger firings ranked by hex
sha256("r28skip:<copy>:<deal>"). Stage 2's B1 list (`lists-2`): trigger pairs, exit-23 `illegal` stops, and other
exit-23 non-trigger firings with int(sha256("r28skipB:<copy>:<deal>"), 16) % 10 == 0. List files hold 'agent deal' lines
(rust_shop_panel --lh-deal-list), copy then deal ascending.

**Comparison rule (section 4):** only shop25_check.TIMING_KEYS are removed, at any depth; identities by Round 27's
gameplay projection (round27_check.gameplay) with thresholds, models and each platform's wheel checked apart; every
declared stream present (empty B1 streams included) before any content compare. Pair comparisons strip only the
enumerated B1 additions (`b1_log`, `b1_track`, `b1_*` row fields).

**Gates (section 4; each a list of failures, PASS when all are empty):** 1 `complete`, 2 `streams`, 3 `pins` (identity,
wheel, model, thresholds, strict manifest at the build head, no scorer override, one dependency set), `identity` (the
Stage 1a reruns equal the Mac record end to end), `exits` (RR78's firing completeness; B1's events), 4 `firing_match`
(the B1 game's whole rr_log equals its control's), 5 `prefix` (cut at the first B1 / B1R event: events, blind and hand
rows 1-23, the rr_track prefix; without a B1 step the whole shared game; consequence 3), 6 `termination` (Ante 8 Boss
row in both arms of an exit-23 pair, same blind index and key; blind counts, wins at 24; truncation and dead ends),
7 `accounting` (step totals with B1, every live check from the log, at most 5 scripted rerolls and 1 trade at exit 23,
the ante never falls).

**No interim looks.** `chunk`, `lists-2` and `identity-1a` print gates, counts and hashes only, and `chunk` prints a
failing game as (gate, copy, deal) only. `stage1` and `stage2` compute everything before printing; on a gate failure they
print the gates only (INVALID EVIDENCE). `stage1` and `stage2` refuse an existing official readout (run once).

**Sign-flip p (section 7):** S = |sum over deals of the integer net flips per deal|; m non-zero deals; exact over all 2^m
sign patterns when m <= 20; otherwise p = (1 + #{|S*| >= S}) / (1 + 1,000,000) with the signs of pattern i drawn as
`numpy.random.default_rng(28).random((1_000_000, m)) < 0.5` (+1 when true), read row by row (batch-size free).
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import replacement_rule as rao  # noqa: E402
import round27_check as rc  # noqa: E402
import rust_shop_panel as rsp  # noqa: E402
import shop09_check as sc  # noqa: E402
import shop10_check as s10  # noqa: E402
import shop21_check as c21  # noqa: E402
import shop22_check as c22  # noqa: E402
import shop25_check as c25  # noqa: E402

CTRL, TREAT = "LH2RR78AOa4", "LH2RR78B1AOa4"
COPIES = (1, 2, 3)
POOL_A, POOL_B = range(964_000, 965_250), range(966_000, 966_600)
BLOCKS = {"A": POOL_A, "B": POOL_B}
SMOKE = range(963_000, 963_020)
SMOKE2 = range(976_200, 976_220)
SMOKE1_SPLIT = (11, 9)          # smoke 1: 11 pairs against the Mac RR78 record, 9 against the Mac RR control
SMOKE_PLATFORM = "linux"        # smoke 1 and smoke 2 run on Linux against the Mac references (Sol r2 finding 1)
EXPERIMENT = range(977_000, 980_000)
EXIT_BLINDS, EXIT_ANTE, WIN_BLINDS = 23, 8, 24
SKIP_TAG, SKIP_PER_COPY, SKIP2_TAG = "r28skip", 10, "r28skipB"
ARCHIVE = Path("~/personal_projects/balatro_rl/archive/round27").expanduser()
# The official readouts (SHOULD-FIX: one fixed destination each, created once and only on PASS; the same home path on
# both machines). A gate failure or Stage 2's scorer ceiling writes a stamped diagnosis file under diagnosis/ instead.
OFFICIAL_DIR = Path("~/personal_projects/balatro_rl/jobs/round28/out").expanduser()
STAGE1_READOUT, SIZING_RECORD, STAGE2_READOUT = "stage1_readout.json", "sizing.json", "stage2_readout.json"
RAW_OUTS = tuple(f"from_mac/B{i:02d}_treatment/results.json" for i in range(1, 13)) + \
    ("from_mac/stageA_treatment/results.json",)
SMOKE_TREATMENT, SMOKE_CONTROL = "from_mac/smoke_treatment/results.json", "from_mac/smoke_control/results.json.gz"
FACTS = ROOT / "notes" / "decisions" / "rust_port" / "round28" / "facts"
FACT_TSVS = (FACTS / "floor_stops.tsv", FACTS / "floor_stops_stageA.tsv")
RR78_IDENTITY = ROOT / "data" / "round27_rr78_966000" / "shop_baseline"
B1_STREAMS = ("b1_log", "b1_track")
STREAM_NAMES = (*rc.STREAM_NAMES, *B1_STREAMS)
B1_LABELS = (rao.B1_LABEL, rao.B1R_LABEL)
TIMING_KEYS = c25.TIMING_KEYS
PINS, PLATFORM_ENGINES = c25.PINS, c25.PLATFORM_ENGINES
GATES = ("complete", "streams", "pins", "identity", "exits", "firing_match", "prefix", "termination", "accounting")
INVALID, PASS = "INVALID EVIDENCE", "PASS"
# go rule, sizing and Stage 2 (plan section 7)
N_PILOT = len(POOL_A) + len(POOL_B)
NET_FLIPS_MIN, TRADES_POOLED_MIN, TRADES_COPY_MIN, TRADES_PROJECTED_MIN, FAIL_MAX = 10, 15, 1, 5, 0.01
TARGET, S_MARGIN, N_COEF, N_STEP, N_MIN, N_RUN_MAX = 0.0020, 1.10, 7.85, 50, 600, 2000
MAC_HOURS_PER_100 = (0.83, 1.07)            # Round 27's Mac rate (plan sections 7 and 10)
STAGE2_TRADES_COPY = 5
Z95 = 1.96
FLIP_DRAWS, FLIP_SEED, FLIP_EXACT_MAX, FLIP_BATCH = 1_000_000, 28, 20, 50_000
SIZING_TOOL, STAGE1_TOOL, STAGE2_TOOL = "round28_check sizing", "round28_check stage1", "round28_check stage2"
RECEIPT_TOOL, AMENDMENT_KEY = rsp.ROUND28_RECEIPT_TOOL, rsp.ROUND28_AMENDMENT_KEY
SUPPLEMENT, SUPPLEMENT_COPIES = range(963_020, 963_060), (2, 3)
HELPS, HURTS = "HELPS", "HURTS"
NS_POS, NS_INC = "NOT SHOWN (positive, under-exposed or sparse)", "NOT SHOWN (inconclusive)"
COUNTED, NOT_COUNTED = ("done", "counted"), ("excluded", "not_counted", "cancelled", "partial")
REMOVAL = ("removed_by", "removed_phase", "removed_visit", "removed_step", "removed_blinds_done")
BACK = ("bought_back", "picked_back")
Refused = sc.Refused
rel, resolve, sha256_file, canonical = sc.rel, sc.resolve, sc.sha256_file, sc.canonical
by_seed, strip_timing, _i, _num = rc.by_seed, c25.strip_timing, c25._i, c21._num  # noqa: SLF001
agent, copy_of, h, list_text, parse_list, keyset = rc.agent, rc.copy_of, rc.h, rc.list_text, rc.parse_list, rc.keyset
read_out, out_jobs, set_failures, gameplay = rc.read_out, rc.out_jobs, rc.set_failures, rc.gameplay


# ------------------------------------------------------------------------------------------------ games
def games_of(jobs: list[tuple[str, dict]], arm: str) -> tuple[dict, list[str]]:
    """{(copy, deal): game} for one arm (round27_check.games_of with the B1 streams); a game = {row, each stream's rows
    of that deal (present streams only), file, identity, flags, seconds_per_game}; a (copy, deal) twice is a failure."""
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
            out[(k, d)] = {"row": r, **{s: v.get(d, []) for s, v in per.items()}, "file": f, "arm": arm,
                           "identity": j.get("identity"), "seconds_per_game": float(j.get("seconds") or 0.0) / n}
    return out, bad


def declared_streams(arm: str, flags: dict | None = None) -> tuple[str, ...]:
    """Every stream a job of `arm` carries: shop25_check's list plus `offers` (written by every run_job, a list even
    without --offer-log), so each identity and no-step compare covers it."""
    return (*c25.expected_streams(arm, flags or {}), "offers")


def stream_failures(label: str, jobs: list[tuple[str, dict]]) -> list[str]:
    """Gate 2: every declared stream of the job's arm is a list in every job (before any content compare)."""
    bad = []
    for f, j in jobs:
        flags = (j.get("identity") or {}).get("flags") or {}
        miss = [s for s in declared_streams(j.get("arm"), flags) if not isinstance(j.get(s), list)]
        if not isinstance(j.get("rows"), list):
            miss.insert(0, "rows")
        if miss:
            bad.append(f"{label} {f}: {j.get('agent')} {j.get('arm')} lacks declared streams {miss}")
    return bad


def exit23(game: dict) -> dict | None:
    """The game's exit-23 RR firing (blinds_done 23, Ante 8) as shop25_check.parse_firings gives it, or None."""
    fir = [f for f in c25.parse_firings(game.get("rr_log", []))[0]
           if _i(f["head"].get("blinds_done")) == EXIT_BLINDS and _i(f["head"].get("ante")) == EXIT_ANTE]
    if len(fir) > 1:
        raise Refused(f"deal {game['row'].get('seed')}: {len(fir)} exit-23 firings")
    return fir[0] if fir else None


def exit23_stop(game: dict) -> str | None:
    f = exit23(game)
    return None if f is None else f["head"].get("firing_stop")


def is_trigger(game: dict) -> bool:
    """Plan section 3: the RR78 firing at exit 23 ended on its floor."""
    return exit23_stop(game) == "floor"


# ------------------------------------------------------------------------------------------------ pool and lists
def pool_and_skips(ctrl: dict) -> tuple[set, set, set]:
    """(pool pairs, illegal skip pairs, hash skip pairs) from RR78 games {(copy, deal): game} (plan section 4)."""
    pool, illegal, other = set(), set(), collections.defaultdict(list)
    for (k, d), g in ctrl.items():
        st = exit23_stop(g)
        if st == "floor":
            pool.add((k, d))
        elif st == "illegal":
            illegal.add((k, d))
        elif st is not None:
            other[k].append(d)
    hashed = {(k, d) for k, v in other.items() for d in sorted(v, key=lambda d: h(SKIP_TAG, k, d))[:SKIP_PER_COPY]}
    return pool, illegal, hashed


def stage2_list(ctrl: dict, copies, deals) -> dict[int, list[int]]:
    """Stage 2's B1 list from a validated chunk control (plan section 7, Lists)."""
    out = {k: [] for k in copies}
    for k in copies:
        for d in deals:
            st = exit23_stop(ctrl[(k, d)])
            if st in ("floor", "illegal") or (st is not None and int(h(SKIP2_TAG, k, d), 16) % 10 == 0):
                out[k].append(d)
    return out


def tsv_pairs() -> set[tuple[int, int]]:
    return {(int(r["copy"]), int(r["deal"])) for p in FACT_TSVS for r in csv.DictReader(open(p), delimiter="\t")}


def archive_list(archive: Path) -> dict[str, str]:
    """{path: sha256} of the archive's own sha256.txt."""
    return {p: sha for sha, p in rc.read_pins(archive / "sha256.txt")}


def load_pinned(pins, archive: Path, paths, thresholds: dict | None = None) -> list[tuple[str, dict]]:
    """The jobs of exactly the pinned `paths` (each pinned, hash checked); `thresholds` collects {path: thresholds}."""
    want = dict((p, sha) for sha, p in rc.read_pins(pins))
    jobs = []
    for p in paths:
        if p not in want:
            raise Refused(f"{p} is not in the pin list {pins}")
        doc, raw = c22.read_results_file(archive / p)
        if hashlib.sha256(raw).hexdigest() != want[p]:
            raise Refused(f"{archive / p}: sha256 is not the pinned {want[p][:16]}")
        jobs += [(p, j) for j in doc["results"]]
        if thresholds is not None:
            thresholds[p] = doc.get("thresholds")
    return jobs


def mac_record(pins, archive: Path, thresholds: dict | None = None) -> tuple[dict, list[str]]:
    return games_of(load_pinned(pins, archive, RAW_OUTS, thresholds), CTRL)


def stage1_lists(ctrl: dict) -> tuple[dict[int, list[int]], dict]:
    pool, illegal, hashed = pool_and_skips(ctrl)
    pairs = pool | illegal | hashed
    lists = {k: sorted(d for kk, d in pairs if kk == k) for k in COPIES}
    return lists, {"pool": pool, "illegal": illegal, "hashed": hashed}


def cmd_lists_1(a) -> int:
    """Rebuild the pool from the archive, require it to equal the two TSVs, write the pin list and the 388-pair list."""
    archive = Path(a.archive).expanduser()
    known = archive_list(archive)
    bad, lines = [], []
    for p in (*RAW_OUTS, SMOKE_TREATMENT, SMOKE_CONTROL):
        got = sha256_file(archive / p) if (archive / p).exists() else None
        if got is None or known.get(f"./{p}", known.get(p)) != got:
            bad.append(f"{p}: file {got}, archive list {known.get(f'./{p}', known.get(p))}")
        lines.append(f"{got}  {p}\n")
    if bad:
        print("\n".join(bad + ["lists-1: FAIL (archive files differ from archive/round27/sha256.txt; nothing written)"]))
        return 1
    od = resolve(a.out)
    od.mkdir(parents=True, exist_ok=True)
    pins = od / "archive_pins.sha256"
    pins.write_text("".join(lines))
    ctrl, dup = mac_record(pins, archive)
    lists, parts = stage1_lists(ctrl)
    bad = dup + set_failures("pool vs floor_stops.tsv + floor_stops_stageA.tsv", tsv_pairs(), parts["pool"])
    outside = sorted(x for x in ctrl if not any(x[1] in b for b in BLOCKS.values()))
    if outside:
        bad.append(f"archive games outside the two blocks: {outside[:5]}")
    if bad:
        print("\n".join(bad + ["lists-1: FAIL (no list written)"]))
        return 1
    lst = od / "stage1_list.txt"
    lst.write_text(list_text(lists))
    n = {kk: len(v) for kk, v in parts.items()}
    by_block = {b: sum(1 for _, d in parts["pool"] if d in rng) for b, rng in BLOCKS.items()}
    print(f"pins: {len(lines)} archive files -> {rel(pins)} sha256 {sha256_file(pins)}")
    print(f"pool {n['pool']} (Stage A {by_block['A']}, Stage B {by_block['B']}) on "
          f"{len({d for _, d in parts['pool']})} deals = the two TSVs; skip {n['illegal'] + n['hashed']} "
          f"(illegal {n['illegal']}, hash {n['hashed']}); pairs {sum(len(v) for v in lists.values())} "
          f"({', '.join(f'copy {k} {len(v)}' for k, v in lists.items())})")
    print(f"{rel(lst)}: sha256 {sha256_file(lst)}")
    return 0


# ------------------------------------------------------------------------------------------------ pins and manifests
def recorded_identity(k: int) -> dict:
    """Round 27's recorded LH2RR78AOa4 identity of copy k (the control's reference, plan section 4 gate 3)."""
    return json.loads((RR78_IDENTITY / f"{agent(k)}+shop{CTRL}" / "identity.json").read_text())


def want_identity(k: int, arm: str) -> dict:
    rec = gameplay(recorded_identity(k))
    return rec if arm == CTRL else {**rec, "b1": rao.b1_config()}


def pin_failures(games: dict, platform: str, thresholds_of) -> list[str]:
    """Gate 3 on games: gameplay identity (control RR78's recorded one, B1 plus the `b1` block), thresholds, the
    platform's wheel, the model pin."""
    bad, seen = [], set()
    for (k, d), g in sorted(games.items()):
        key = (k, g["arm"], g["file"], canonical(g["identity"]))
        if key in seen:
            continue
        seen.add(key)
        got, lab = g["identity"] or {}, f"copy {k} {g['arm']} ({g['file']})"
        want = want_identity(k, g["arm"])
        if canonical(gameplay(got)) != canonical(want):
            bad.append(f"{lab}: gameplay identity differs in {sc.differing_keys(gameplay(got), want)}")
        if got.get("model_sha256") != PINS[k]:
            bad.append(f"{lab}: model sha256 {str(got.get('model_sha256'))[:16]} is not the pin {PINS[k][:16]}")
        if canonical(got.get("engine")) != canonical(PLATFORM_ENGINES.get(platform)):
            bad.append(f"{lab}: engine {got.get('engine')} is not the {platform} wheel")
        if canonical(thresholds_of(g["file"])) != canonical(recorded_identity(k).get("thresholds")):
            bad.append(f"{lab}: thresholds are not Round 27's")
    return bad


def manifest_failures(outs: list[dict], head: str, route: str, platform: str) -> list[str]:
    """Gate 3 on Round 28 outs: the strict manifest at the build head and route, no scorer override, the platform's
    wheel, one dependency set, the identities those of the games."""
    bad, deps = [], set()
    for o in outs:
        m, lab = o["manifest"], o["path"]
        if m.get("git") != head:
            bad.append(f"{lab}: manifest git {m.get('git')} is not the build head {head}")
        if "round27" in m or m.get("round28") != route:
            bad.append(f"{lab}: manifest route {m.get('round28')!r} (round27 key {'round27' in m}), expected {route!r}")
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


def new_gates() -> dict[str, list[str]]:
    return {g: [] for g in GATES}


def status_of(gates: dict) -> str:
    return PASS if not any(gates.values()) else INVALID


def gate_lines(gates: dict, redact: bool = False) -> list[str]:
    """Failures (first 20 per gate) and the gate summary; `redact`: the (copy, deal) of a failing game only."""
    out = []
    for g in GATES:
        xs = gates[g]
        if redact:
            xs = sorted({_redact(x) for x in xs})
        out += [f"FAIL [{g}] {x}" for x in xs[:20]] + ([f"... {len(xs) - 20} more [{g}]"] if len(xs) > 20 else [])
    return out + ["gates: " + ", ".join(f"{g} {'PASS' if not gates[g] else 'FAIL'}" for g in GATES)]


def _redact(msg: str) -> str:
    import re
    m = re.search(r"copy (\d)\D.*?deal (\d+)", msg) or re.search(r"copy (\d).*?(\d{6})", msg)
    return f"copy {m.group(1)} deal {m.group(2)}" if m else msg.split(":")[0]


def outs_of(paths) -> list[dict]:
    return [read_out(x) for x in paths]


def thresholds_map(outs: list[dict]) -> dict:
    return {o["path"]: o["doc"].get("thresholds") for o in outs}


def other_arm_failures(outs: list[dict], arm: str) -> list[str]:
    return [f"{o['path']}: other jobs {sorted(other)}" for o in outs
            if (other := {(j["agent"], j["arm"]) for j in o["doc"]["results"] if j["arm"] != arm})]


def list_file_failures(outs: list[dict], sha: str, label: str) -> list[str]:
    return [f"{o['path']}: played a list file other than the {label} ({str(sha)[:16]})" for o in outs
            if (o["manifest"].get("deals") or {}).get("file_sha256") != sha]


def arm_checks(outs: list[dict], arm: str, want: set, head: str, route: str, platform: str,
               gates: dict) -> dict:
    """Gates 1-3 and each game's own gates (exits, termination, accounting) for one arm's outs against the expected
    (copy, deal) set `want`. Returns the arm's games."""
    jobs = out_jobs(outs)
    games, dup = games_of(jobs, arm)
    gates["complete"] += dup + other_arm_failures(outs, arm)
    for o in outs:
        gates["complete"] += rc.out_complete_failures(o)
    gates["complete"] += set_failures(f"{arm} games played vs the expected pairs", want, set(games))
    gates["streams"] += stream_failures(arm, jobs)
    gates["pins"] += pin_failures(games, platform, thresholds_map(outs).get) + \
        manifest_failures(outs, head, route, platform)
    if not gates["streams"]:
        for (k, d) in sorted(want & set(games)):
            game_gates(gates, games[(k, d)], f"copy {k} {arm} deal {d}", k, d)
    return games


# ------------------------------------------------------------------------------------------------ per-game gates
def b1_steps(row: dict) -> int:
    return _i(row.get("b1_steps"), 0) or 0


def rr_view(game: dict) -> dict:
    """The game as RR78's own checks read it: B1's events removed (all at exit 23, after every RR firing's
    events_before), B1's steps taken off the step counts, the b1_* row fields and B1 streams dropped."""
    row = {k: v for k, v in game["row"].items() if not k.startswith("b1_")}
    n = b1_steps(game["row"])
    for k in ("steps", "engine_steps"):
        if k in row:
            row[k] = int(row[k]) - n
    out = {k: v for k, v in game.items() if k not in B1_STREAMS}
    return {**out, "row": row, "events": [e for e in game.get("events", []) if e.get("rule") not in B1_LABELS]}


def game_gates(gates: dict, game: dict, lab: str, k: int, d: int) -> None:
    """Exits, termination and accounting of one game (either arm): RR78's checks on `rr_view`, B1's own on the B1 arm."""
    view = rr_view(game)
    ex, acc = rc.game_failures({(k, d): view}, k, rc.TREAT, [d])     # round27_check's TREAT is RR78 (Antes 4-8)
    gates["exits"] += ex + boundary_failures(lab, game) + anchor_failures(lab, game)
    gates["accounting"] += acc
    gates["termination"] += termination_failures(lab, game)
    try:
        if game["arm"] == TREAT:
            ex2, acc2 = b1_failures(lab, game)
            gates["exits"] += ex2
            gates["accounting"] += acc2
        elif any(x.startswith("b1_") for x in game["row"]) or any(s in game for s in B1_STREAMS):
            gates["accounting"].append(f"{lab}: B1 fields or streams on the control arm")
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        gates["accounting"].append(f"{lab}: B1 rows unreadable ({e!r})")


def termination_failures(lab: str, game: dict) -> list[str]:
    """Gate 6 per game: blind counts reconcile with the row; a win clears blind 24 and is recorded at 24 blinds; the
    game_end outcome, the run row and the blind rows agree (a win, or a loss on the last blind row); no truncation or
    dead end from any of them (each named); an exit-23 game has its Ante 8 Boss row at blind 24 (index 24)."""
    bad = []
    r, blinds = game["row"], game.get("blinds", [])
    won = bool(int(r["won"]))
    beaten = [b for b in blinds if b.get("outcome") == "beaten"]
    if len(beaten) != int(r["blinds"]):
        bad.append(f"{lab}: {len(beaten)} beaten blind rows, game row blinds {r['blinds']}")
    if won:
        b24 = [b for b in blinds if int(b["blind_no"]) == WIN_BLINDS]
        if int(r["blinds"]) != WIN_BLINDS or len(b24) != 1 or b24[0].get("outcome") != "beaten":
            bad.append(f"{lab}: a win not recorded at 24 blinds with blind 24 beaten")
    elif int(r["blinds"]) >= WIN_BLINDS:
        bad.append(f"{lab}: 24 blinds without a win")
    if int(r.get("dead_end", 0)):
        bad.append(f"{lab}: dead end")
    if odd := sorted({b.get("outcome") for b in blinds} - {"beaten", "lost"}):
        bad.append(f"{lab}: blind rows ending {odd} (a dead end or truncation)")
    last = blinds[-1].get("outcome") if blinds else None
    if last != ("beaten" if won else "lost"):
        bad.append(f"{lab}: the last blind row ends {last!r}, the run row says won {int(won)}")
    ends = game.get("game_end", [])
    if len(ends) != 1:
        bad.append(f"{lab}: {len(ends)} game_end rows")
    elif ends[0].get("outcome") == "truncated":
        bad.append(f"{lab}: truncated by a step cap")
    elif ends[0].get("outcome") == "dead_end":
        bad.append(f"{lab}: dead end (game_end)")
    elif ends[0].get("outcome") != ("won" if won else "lost"):
        bad.append(f"{lab}: game_end outcome {ends[0].get('outcome')!r}, the run row says won {int(won)}")
    if exit23(game) is not None:
        boss = [b for b in blinds if _i(b.get("ante")) == EXIT_ANTE and b.get("slot") == "Boss"]
        if len(boss) != 1 or _i(boss[0].get("blind_index")) != WIN_BLINDS or _i(boss[0].get("blind_no")) != WIN_BLINDS:
            bad.append(f"{lab}: an exit-23 game without one Ante 8 Boss row at blind 24 (index 24)")
    return bad


def boundary_failures(lab: str, game: dict) -> list[str]:
    """Each RR firing's (and B1's) recorded blinds_done equals the beaten BlindRecorder rows that ended at or before
    the firing's step (plan section 3: the trigger is read from these fields, so they are checked against the blind
    record, not trusted)."""
    ends = [_i(b.get("end_step")) for b in game.get("blinds", []) if b.get("outcome") == "beaten"]
    heads = [("RR firing", f["head"]) for f in c25.parse_firings(game.get("rr_log", []))[0]]
    heads += [("B1", game["b1_log"][0])] if game.get("b1_log") else []
    bad = []
    for what, hd in heads:
        st, bd = _i(hd.get("step")), _i(hd.get("blinds_done"))
        n = None if st is None else sum(1 for e in ends if e is not None and e <= st)
        if n is None or bd != n:
            bad.append(f"{lab}: {what} at step {hd.get('step')} (visit {hd.get('visit')}) records blinds_done "
                       f"{hd.get('blinds_done')}, {n} blinds beaten by then")
    return bad


def anchor_failures(lab: str, game: dict) -> list[str]:
    """Sol r2 finding 3: each RR firing ends where AO's firing at the same visit and ante starts (RR's entry step plus
    its executed steps, a reroll each and 2 for a swap, plus B1's steps at B1's exit, is AO's entry step), so a
    firing's step cannot move with its blinds_done; a cash_joker stop holds a Bull or Bootstraps on the firing's last
    look. Both held on every archived Round 27 RR and RR78 firing."""
    ao = collections.defaultdict(list)
    for x in game.get("ao_log") or []:
        ao[(_i(x.get("visit")), _i(x.get("ante")))].append(x)
    b1 = game.get("b1_log") or []
    b1_at = (_i(b1[0].get("visit")), _i(b1[0].get("ante"))) if b1 else None
    bad = []
    for f in c25.parse_firings(game.get("rr_log", []))[0]:
        hd = f["head"]
        at, st = (_i(hd.get("visit")), _i(hd.get("ante"))), _i(hd.get("step"))
        n = len(f["rerolls"]) + (2 if _i(hd.get("firing_swap_k")) not in (-1, None) else 0) + \
            (b1_steps(game["row"]) if at == b1_at else 0)
        m = ao.get(at, [])
        if st is None or len(m) != 1 or _i(m[0].get("step")) != st + n:
            bad.append(f"{lab}: RR firing at visit {hd.get('visit')} (ante {hd.get('ante')}) entry {hd.get('step')} + "
                       f"{n} steps is not AO's entry there (AO rows at steps {[x.get('step') for x in m]})")
        last = f["evals"][-1]
        if hd.get("firing_stop") == "cash_joker" and (_i(last.get("held_bull")) or 0) + \
                (_i(last.get("held_bootstraps")) or 0) <= 0:
            bad.append(f"{lab}: RR firing at visit {hd.get('visit')} stops cash_joker with no Bull or Bootstraps "
                       f"recorded on its last look")
    return bad


def parse_b1(rows: list[dict]) -> tuple[list[dict], list[dict], list[str]]:
    """One game's b1_log rows -> (eval rows, reroll rows, structural failures): eval, [reroll, eval]..., ending on an
    eval; k continues by one per reroll."""
    evals, rr, bad = [], [], []
    for i, e in enumerate(rows):
        want = "eval" if i % 2 == 0 else "reroll"
        if e.get("kind") != want:
            bad.append(f"b1_log row {i + 1} is a {e.get('kind')!r} row, expected {want}")
            break
        (evals if want == "eval" else rr).append(e)
    if rows and rows[-1].get("kind") != "eval":
        bad.append("b1_log ends with a reroll")
    for j, e in enumerate(evals):
        if evals and _i(e.get("k")) != _i(evals[0].get("k"), 0) + j:
            bad.append(f"b1_log eval {j + 1}: k {e.get('k')} is not the first look's k + {j}")
    for j, r in enumerate(rr):
        if _i(r.get("k")) != _i(evals[0].get("k"), 0) + j + 1:
            bad.append(f"b1_log reroll {j + 1}: k {r.get('k')} out of order")
    return evals, rr, bad


FAIL_COUNTS = ("current_fail", "preflight_fail", "scorer_fail")


def failed_of(e: dict) -> bool:
    """An eval row's fail-closed bit, derived from its three failure counts (never the logged `failed` field)."""
    return any((_i(e.get(c)) or 0) != 0 for c in FAIL_COUNTS)


INEL = tuple(c for c in rao.PAIR_COUNTS if c.startswith("inel_"))


def preflight_failures(e: dict) -> list[str]:
    """Sol r2 finding 4: R pre-flights only after a scored current board (current_attempt 1, current_fail 0), and then
    each eligible pair once (pairs_legal minus the ineligible counts); after a current-board failure, or with no
    current attempt, there is none (replacement_rule.evaluate; held on every archived Round 27 RR and RR78 eval row)."""
    c = {x: _i(e.get(x)) for x in ("current_attempt", "current_fail", "preflight_attempts", "pairs_legal", *INEL)}
    if any(v is None or v < 0 for v in c.values()):
        return [f"preflight counts unreadable or negative {c}"]
    if c["current_attempt"] == 0 or c["current_fail"] == 1:
        return [] if c["preflight_attempts"] == 0 else \
            [f"{c['preflight_attempts']} preflights without a scored current board {c}"]
    eligible = c["pairs_legal"] - sum(c[x] for x in INEL)
    return [] if c["preflight_attempts"] == eligible else \
        [f"{c['preflight_attempts']} preflights, {eligible} eligible pairs (pairs_legal minus ineligible) {c}"]


def count_failures(e: dict) -> list[str]:
    """An eval row's failure and attempt counts are consistent: current_fail <= current_attempt <= 1; preflight ok +
    fail = attempts; scorer failures + degenerate <= preflight ok; preflights only after a scored current board, one
    per eligible pair (`preflight_failures`); the logged `failed` is the derived bit."""
    c = {x: _i(e.get(x)) for x in ("current_attempt", "current_fail", "preflight_attempts", "preflight_ok",
                                   "preflight_fail", "scorer_fail", "degenerate", "failed")}
    if any(v is None or v < 0 for v in c.values()):
        return [f"counts unreadable or negative {c}"]
    bad = preflight_failures(e)
    if not (c["current_fail"] <= c["current_attempt"] <= 1 and
            c["preflight_ok"] + c["preflight_fail"] == c["preflight_attempts"] and
            c["scorer_fail"] + c["degenerate"] <= c["preflight_ok"]):
        bad.append(f"failure counts disagree with their attempts {c}")
    if bool(c["failed"]) != failed_of(e):
        bad.append(f"logged failed {c['failed']}, the failure counts say {int(failed_of(e))}")
    return bad


def look_of(e: dict) -> rao.B1Look:
    """The B1Look an eval row records (the stop decision's whole input), its failure bit derived from the counts."""
    return rao.B1Look(outcome=e.get("outcome"), failed=failed_of(e), guard=bool(_i(e.get("guard"), 1)),
                      cash_joker=(_i(e.get("held_bull"), 0) + _i(e.get("held_bootstraps"), 0)) > 0,
                      scripted=_i(e.get("k"), 99), dollars=_i(e.get("dollars"), -1), price=_i(e.get("look_price"), 999),
                      legal=bool(_i(e.get("reroll_legal"), 0)))


B1_BOUND = ("seed", "visit", "step", "blinds_done", "events_before", "hash_before", "rr_rerolls")


def cut_of(f23: dict) -> tuple[int | None, int | None]:
    """(step, event index) where B1 starts, derived from RR78's exit-23 firing: its entry plus its executed rerolls (a
    trigger firing stopped on its floor, so it took no swap)."""
    n = len(f23["rerolls"])
    st, eb = _i(f23["head"].get("step")), _i(f23["head"].get("events_before"))
    return (None if st is None else st + n), (None if eb is None else eb + n)


def b1_event_failures(seg: list[dict], rr: list[dict], swaps: list[dict]) -> list[str]:
    """B1's events against its log: each B1R reroll in the shop at Ante 8 at the row's price and dollars before; the
    trade's sale of the evaluated joker at the look's dollars and its buy of the evaluated offer at its cost after the
    sale credit."""
    bad = []
    for j, (e, x) in enumerate(zip(seg, rr)):
        if (e.get("phase"), _i(e.get("ante")), _i(e.get("cost")), _i(e.get("dollars"))) != \
                ("shop", EXIT_ANTE, _i(x.get("price")), _i(x.get("dollars_before"))):
            bad.append(f"B1R event {j + 1} (phase {e.get('phase')}, ante {e.get('ante')}, cost {e.get('cost')}, "
                       f"dollars {e.get('dollars')}) is not its reroll row's (price {x.get('price')}, dollars "
                       f"{x.get('dollars_before')})")
    if swaps:
        sale, buy, x = seg[len(rr)], seg[len(rr) + 1], swaps[0]
        d0, sv = _i(x.get("dollars")), _i(x.get("sale_credit"))
        if (sale.get("phase"), _i(sale.get("ante")), sale.get("key"), _i(sale.get("dollars"))) != \
                ("shop", EXIT_ANTE, x.get("sell_key"), d0):
            bad.append(f"B1 sale event {sale} is not the evaluated sale of {x.get('sell_key')} at {d0}")
        if (buy.get("phase"), _i(buy.get("ante")), buy.get("key"), _i(buy.get("cost")), _i(buy.get("dollars"))) != \
                ("shop", EXIT_ANTE, x.get("buy_key"), _i(x.get("cost")), None if None in (d0, sv) else d0 + sv):
            bad.append(f"B1 buy event {buy} is not the evaluated buy of {x.get('buy_key')} at cost {x.get('cost')} "
                       f"after the sale credit")
    return bad


def retention_failures(swap: dict | None, b1_track: list[dict], rr_track: list[dict], entry: int | None,
                       sale_step: int | None) -> list[str]:
    """B1's retention rows against its trade: the b1_track row names the sold and bought jokers of the evaluated pair
    (step B1's entry); an RR acquisition of the sold joker still open at the sale closes with removed_by B1 at the
    sale's step; no other rr_track row is closed by B1."""
    bad = []
    sid = None if swap is None else _i(swap.get("sell_sid"))
    if swap is not None and len(b1_track) == 1:
        t = b1_track[0]
        got = (_i(t.get("sold_sid")), _i(t.get("bought_sid")), t.get("sold_key"), t.get("bought_key"), _i(t.get("step")))
        want = (sid, _i(swap.get("buy_sid")), swap.get("sell_key"), swap.get("buy_key"), entry)
        if got != want:
            bad.append(f"b1_track row (sold sid, bought sid, keys, step) {got}, the trade {want}")
    for t in rr_track:
        by, rs_ = t.get("removed_by") or "", _i(t.get("removed_step"))
        mine = sid is not None and _i(t.get("bought_sid")) == sid
        if by == rao.B1_LABEL and not (mine and rs_ == sale_step):
            bad.append(f"rr_track row {t.get('swap_no')} closed by B1 at step {t.get('removed_step')}, not B1's sale of "
                       f"sid {sid} at step {sale_step}")
        elif mine and by != rao.B1_LABEL and not (by and rs_ is not None and sale_step is not None and rs_ < sale_step):
            bad.append(f"rr_track row {t.get('swap_no')} (sid {sid}) open at B1's sale but not closed removed_by B1 "
                       f"(removed_by {by!r} at {t.get('removed_step')})")
    return bad


def b1_failures(lab: str, game: dict) -> tuple[list[str], list[str]]:
    """(exits failures, accounting failures) of one B1-arm game: trigger and consequence 3, the b1_log structure and
    stop decisions re-derived through B1_GATES, the live checks from the log, the events, counters, retention rows, the
    scripted cap and one trade at exit 23, the step totals."""
    ex, acc = [], []
    r, log = game["row"], game.get("b1_log", [])
    f23 = exit23(game)
    trig = f23 is not None and f23["head"].get("firing_stop") == "floor"
    q = lambda c: _i(r.get(f"b1_{c}"), -1)  # noqa: E731
    if any(f"b1_{c}" not in r for c in rao.B1Tracker.COLUMNS):
        acc.append(f"{lab}: B1 counters missing from the game row")
        return ex, acc
    if not trig:
        if log or game.get("b1_track") or any(q(c) for c in rao.B1Tracker.COLUMNS):
            ex.append(f"{lab}: B1 rows or counters off the trigger (consequence 3)")
        if [e for e in game.get("events", []) if e.get("rule") in B1_LABELS]:
            ex.append(f"{lab}: B1-labelled events off the trigger")
        return ex, acc
    evals, rr, pb = parse_b1(log)
    ex += [f"{lab}: {x}" for x in pb]
    if not evals:
        ex.append(f"{lab}: a trigger game without a b1_log eval row (consequence 3)")
        return ex, acc
    head = evals[0]
    if any(canonical({x: e.get(x) for x in B1_BOUND}) != canonical({x: head.get(x) for x in B1_BOUND}) for e in log):
        ex.append(f"{lab}: b1_log rows differ in the boundary")
    summ = {x: head.get(x) for x in rao.RR_FIRING_FIELDS}
    if any(canonical({x: e.get(x) for x in rao.RR_FIRING_FIELDS}) != canonical(summ) for e in log):
        ex.append(f"{lab}: b1_log rows differ in the summary")
    if any(_i(e.get("ante")) != EXIT_ANTE or _i(e.get("blinds_done")) != EXIT_BLINDS for e in log):
        ex.append(f"{lab}: a b1_log row off exit 23 at Ante 8")
    n_rr = len(f23["rerolls"])
    if _i(head.get("rr_rerolls")) != n_rr or _i(head.get("k")) != n_rr:
        ex.append(f"{lab}: B1's first look k {head.get('k')} / rr_rerolls {head.get('rr_rerolls')}, RR78 rerolled {n_rr}")
    cut_step, cut_ev = cut_of(f23)
    if _i(head.get("step")) != cut_step:
        ex.append(f"{lab}: B1 at step {head.get('step')}, RR78's exit-23 firing entry + its rerolls is {cut_step}")
    if _i(head.get("visit")) != _i(f23["head"].get("visit")):
        ex.append(f"{lab}: B1 at visit {head.get('visit')}, RR78's exit-23 firing at {f23['head'].get('visit')}")
    stop = head.get("firing_stop")
    if stop not in rao.B1_STOPS:
        ex.append(f"{lab}: unknown B1 stop {stop!r}")
    for j, e in enumerate(evals):
        ex += [f"{lab}: look {j + 1}: {x}" for x in count_failures(e)]
        got = rao.b1_stop(look_of(e))
        want = "" if j + 1 < len(evals) else stop
        if got != want:
            ex.append(f"{lab}: look {j + 1} re-derives stop {got!r} through B1_GATES, the log says {want!r}")
        if e.get("outcome") == "swap" and j + 1 < len(evals):
            ex.append(f"{lab}: a swap before the last look")
    swaps = [e for e in evals if e.get("outcome") == "swap" and stop == "b1_swap"]
    swap_k = _i(swaps[0].get("k")) if swaps else -1
    if _i(head.get("firing_evaluations")) != len(evals) or _i(head.get("firing_rerolls")) != len(rr) or \
            _i(head.get("firing_spend")) != sum(_i(x.get("price"), 0) for x in rr) or _i(head.get("firing_swap_k")) != swap_k:
        ex.append(f"{lab}: B1 summary disagrees with its rows")
    # the live checks, from the log
    for j, x in enumerate(rr):
        p, b, a_ = _num(x.get("price")), _num(x.get("dollars_before")), _num(x.get("dollars_after"))
        if None in (p, b, a_) or p != b - a_ or b < 0 or a_ < 0 or _i(x.get("floor")) != rao.B1_CONFIG.floor:
            acc.append(f"{lab}: B1 reroll {j + 1}: price {p}, dollars {b} -> {a_}, floor {x.get('floor')}")
        if p != _num(evals[j].get("look_price")) or _num(evals[j].get("dollars")) != b:
            acc.append(f"{lab}: B1 reroll {j + 1} is not at the look's price and dollars")
        if _num(evals[j + 1].get("dollars")) != a_:
            acc.append(f"{lab}: the look after B1 reroll {j + 1} does not start at its dollars_after")
    for e in swaps:
        sv, cost, a_, d0 = _i(e.get("sell_value")), _i(e.get("cost")), _i(e.get("a")), _i(e.get("dollars"))
        if not (e.get("sale_hash") and e.get("buy_hash")) or _i(e.get("sale_credit")) != sv or \
                _i(e.get("buy_price_live")) != cost or _i(e.get("dollars_after_trade")) != a_ or a_ is None or a_ < 0 or \
                None in (sv, cost, d0) or d0 < 0 or d0 + sv < 0 or a_ != d0 + sv - cost or _num(e.get("r")) is None or \
                float(e["r"]) < rao.CONFIG.margin or (_num(e.get("lb")) or 0) <= 0:
            acc.append(f"{lab}: B1 trade fails a live check (raw cash before and after the sale, final cash) or R's pass "
                       f"test at reserve 0 (look k {e.get('k')})")
    if n_rr + len(rr) > rao.B1_CONFIG.max_scripted or (f23["head"].get("firing_swap_k") not in (-1, "-1") and swaps):
        acc.append(f"{lab}: scripted rerolls {n_rr} + {len(rr)} at exit 23, or two trades")
    # events: B1's steps right after RR78's at exit 23, before the exit
    ev = game.get("events", [])
    eb = _i(head.get("events_before"), -1)
    want = [("Reroll", rao.B1R_LABEL)] * len(rr) + ([("SellJoker", rao.B1_LABEL), ("BuyCard", rao.B1_LABEL)] if swaps else [])
    got = [(e.get("action"), e.get("rule")) for e in ev[eb:eb + len(want)]]
    rr_eb = _i(f23["head"].get("events_before"), -1)
    rr_n = len(f23["rerolls"])
    if eb < 0 or eb != cut_ev or got != want:
        ex.append(f"{lab}: B1 events {got} at {eb} (RR78's firing at {rr_eb} with {rr_n} steps), expected {want}")
    else:
        ex += [f"{lab}: {x}" for x in b1_event_failures(ev[eb:eb + len(want)], rr, swaps)]
    nxt = ev[eb + len(want)] if 0 <= eb + len(want) < len(ev) else {}
    if want and not (nxt.get("action") == "NextRound" and nxt.get("rule") == "" and nxt.get("phase") == "shop"):
        ex.append(f"{lab}: B1's steps are not followed by the agent's exit")
    lab_n = collections.Counter(e.get("rule") for e in ev)
    if lab_n.get(rao.B1R_LABEL, 0) != len(rr) or lab_n.get(rao.B1_LABEL, 0) != 2 * len(swaps):
        ex.append(f"{lab}: events labelled B1R {lab_n.get(rao.B1R_LABEL, 0)} / B1 {lab_n.get(rao.B1_LABEL, 0)}, the log "
                  f"{len(rr)} / {2 * len(swaps)}")
    # counters, retention, step totals
    cnt = {"firings": 1, "evaluations": len(evals), "rerolls": len(rr), "spend": sum(_i(x.get("price"), 0) for x in rr),
           "swaps": len(swaps), "swaps_first_look": int(bool(swaps) and not rr),
           "swaps_after_reroll": int(bool(swaps) and bool(rr)), "steps": len(rr) + 2 * len(swaps),
           **{f"out_{o}": sum(1 for e in evals if e.get("outcome") == o) for o in rao.OUTCOMES},
           **{f"stop_{s}": int(stop == s) for s in rao.B1_STOPS},
           "current_attempts": sum(_i(e.get("current_attempt"), 0) for e in evals),
           "current_fails": sum(_i(e.get("current_fail"), 0) for e in evals),
           **{c: sum(_i(e.get(c), 0) for e in evals) for c in rao.PAIR_COUNTS}}
    if diff := sorted(c for c, v in cnt.items() if q(c) != v):
        acc.append(f"{lab}: b1_ counters disagree with the log in {diff[:6]}")
    tr = game.get("b1_track", [])
    if len(tr) != len(swaps) or any(_i(t.get("k")) != swap_k for t in tr):
        acc.append(f"{lab}: {len(tr)} b1_track rows for {len(swaps)} B1 trades")
    acc += [f"{lab}: {x}" for x in retention_failures(swaps[0] if swaps else None, tr, game.get("rr_track", []),
                                                         cut_step, cut_step + len(rr))]
    if not (int(r["engine_steps"]) == int(r["steps"]) == int(r["agent_steps"]) + int(r["rule_swaps"]) +
            int(r["rr_steps"]) + q("steps")):
        acc.append(f"{lab}: steps {r['steps']} engine {r['engine_steps']} != agent {r['agent_steps']} + AO "
                   f"{r['rule_swaps']} + RR {r['rr_steps']} + B1 {q('steps')}")
    return ex, acc


# ------------------------------------------------------------------------------------------------ pair gates
def b1_free(game: dict) -> dict:
    """The game without the enumerated B1 additions (b1_log, b1_track, b1_* row fields)."""
    out = {k: v for k, v in game.items() if k not in B1_STREAMS}
    return {**out, "row": {k: v for k, v in game["row"].items() if not k.startswith("b1_")}}


def stepped(game: dict) -> bool:
    return b1_steps(game["row"]) > 0


def track_prefix(rows: list[dict], cut: int) -> list[dict]:
    """rr_track rows as known strictly before step `cut`: acquisitions, and removal / buy-back / pick-back updates
    recorded before it; end_blinds_done ignored (plan section 4, comparison rule)."""
    out = []
    for t in rows:
        x = {c: t.get(c) for c in rao.RR_TRACK_COLUMNS if c not in (*REMOVAL, *BACK, "bought_back_step",
                                                                       "picked_back_step", "end_blinds_done")}
        if (_i(t.get("step"), cut) or 0) >= cut:
            x["acquired_from_cut"] = True
        rs_ = _i(t.get("removed_step"))
        x.update({c: t.get(c) for c in REMOVAL} if rs_ is not None and rs_ < cut else {c: "" for c in REMOVAL})
        for col in BACK:
            st = _i(t.get(f"{col}_step"))
            x[col], x[f"{col}_step"] = (t.get(col), t.get(f"{col}_step")) if st is not None and st < cut else (0, "")
        out.append(x)
    return out


def _pre_boss(rows: list[dict], key: str) -> list[dict]:
    return [x for x in rows if _i(x.get(key), 99) <= EXIT_BLINDS]


def pair_failures(lab: str, c: dict, t: dict) -> tuple[list[str], list[str], list[str]]:
    """(firing_match, prefix, termination) failures of one B1 game `t` against its control `c` (gates 4-6)."""
    fm, pf, te = [], [], []
    if canonical(strip_timing(c.get("rr_log", []))) != canonical(strip_timing(t.get("rr_log", []))):
        fm.append(f"{lab}: the B1 game's rr_log differs from its control's")
    if not stepped(t):
        flags = (c.get("identity") or {}).get("flags") or {}
        pf += c25.compare_games(f"{lab} (no B1 step)", b1_free(c), b1_free(t), declared_streams(CTRL, flags))
    else:
        head = (t.get("b1_log") or [{}])[0]
        f23 = exit23(c)
        cut_step, cut = cut_of(f23) if f23 is not None else (None, None)   # from the control's RR78 firing, never b1_log
        ec, et = c.get("events", []), t.get("events", [])
        first = next((i for i, e in enumerate(et) if e.get("rule") in B1_LABELS), None)
        if cut is None or cut_step is None or (_i(head.get("events_before")), _i(head.get("step"))) != (cut, cut_step):
            pf.append(f"{lab}: B1 at event {head.get('events_before')} step {head.get('step')}, the control's exit-23 "
                      f"firing gives {cut} / {cut_step}")
            cut, cut_step = -1, -1
        if cut < 0 or first != cut or len(ec) < cut:
            pf.append(f"{lab}: first B1 event {first}, the derived cut {cut}, control events {len(ec)}")
        elif canonical(strip_timing(ec[:cut])) != canonical(strip_timing(et[:cut])):
            pf.append(f"{lab}: events differ before the first B1 event")
        hc = [x for x in c.get("hand_events", []) if not (_i(x.get("ante")) == EXIT_ANTE and x.get("boss"))]
        ht = [x for x in t.get("hand_events", []) if not (_i(x.get("ante")) == EXIT_ANTE and x.get("boss"))]
        if canonical(strip_timing(hc)) != canonical(strip_timing(ht)):
            pf.append(f"{lab}: hand events before the Ante 8 Boss differ")
        for s, key in (("blinds", "blind_no"), ("hands", "blind_no")):
            xs, ys = _pre_boss(c.get(s, []), key), _pre_boss(t.get(s, []), key)
            if canonical(strip_timing(xs)) != canonical(strip_timing(ys)):
                pf.append(f"{lab}: {s} rows 1-23 differ")
        if len({int(b["blind_no"]) for b in _pre_boss(t.get("blinds", []), "blind_no")}) != EXIT_BLINDS or \
                len(_pre_boss(c.get("blinds", []), "blind_no")) != EXIT_BLINDS:
            pf.append(f"{lab}: blind rows 1-23 not complete in both arms")
        if canonical(track_prefix(c.get("rr_track", []), cut_step)) != canonical(track_prefix(t.get("rr_track", []),
                                                                                             cut_step)):
            pf.append(f"{lab}: rr_track differs before the first B1 step")
    if exit23(c) is not None:
        bc = [b for b in c.get("blinds", []) if _i(b.get("ante")) == EXIT_ANTE and b.get("slot") == "Boss"]
        bt = [b for b in t.get("blinds", []) if _i(b.get("ante")) == EXIT_ANTE and b.get("slot") == "Boss"]
        if len(bc) != 1 or len(bt) != 1 or (bc[0].get("blind_index"), bc[0].get("blind_key")) != \
                (bt[0].get("blind_index"), bt[0].get("blind_key")):
            te.append(f"{lab}: Ante 8 Boss rows {len(bc)} / {len(bt)}, or a different blind index or key")
    return fm, pf, te


def pair_gates(gates: dict, ctrl: dict, treat: dict, keys) -> None:
    if gates["streams"]:                              # stream presence before any content compare
        return
    for k, d in sorted(keys):
        c, t, lab = ctrl.get((k, d)), treat.get((k, d)), f"copy {k} deal {d}"
        if c is None or t is None:
            continue                                  # gate 1 reports it
        try:
            fm, pf, te = pair_failures(lab, c, t)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            fm, pf, te = [], [f"{lab}: pair unreadable ({e!r})"], []
        gates["firing_match"] += fm
        gates["prefix"] += pf
        gates["termination"] += te


def identity_failures(ref: dict, new: dict, keys) -> list[str]:
    """Stage 1a / smoke 1: each Linux RR78 game equals its Mac record end to end (row and every declared stream,
    timing keys removed)."""
    bad = []
    for k, d in sorted(keys):
        a, b = ref.get((k, d)), new.get((k, d))
        if a is None or b is None:
            bad.append(f"copy {k} deal {d}: {'Mac record' if a is None else 'Linux game'} missing")
            continue
        flags = (b.get("identity") or {}).get("flags") or {}
        bad += c25.compare_games(f"copy {k} deal {d}", a, b, declared_streams(CTRL, flags))
    return bad


# ------------------------------------------------------------------------------------------------ smoke 1 and 2
def smoke1_reference(pins, archive: Path, gates: dict) -> tuple[dict, dict]:
    """Smoke 1's two Mac references (the RR78 smoke record, the RR smoke control), each pinned, every declared stream
    present, identity / model / thresholds / Mac wheel checked against its own recorded identity (RR78's, RR's), and
    the archived 11 / 9 split over s1 963000-963019."""
    th: dict = {}
    j78 = load_pinned(pins, archive, (SMOKE_TREATMENT,), th)
    jrr = load_pinned(pins, archive, (SMOKE_CONTROL,), th)
    mac78, d1 = games_of(j78, CTRL)
    macrr, d2 = rc.games_of(jrr, rc.CTRL)
    gates["complete"] += d1 + d2
    gates["streams"] += stream_failures("Mac RR78 record", j78) + stream_failures("Mac RR control", jrr)
    gates["pins"] += [f"Mac record: {x}" for x in pin_failures(mac78, "mac", th.get)]
    gates["pins"] += [f"Mac RR control: {x}" for x in rc.pin_failures(macrr, rc.CTRL, lambda f: "mac", th.get)]
    want = {(1, d) for d in SMOKE}
    gates["complete"] += set_failures("Mac smoke control", want, set(macrr))
    eleven = set(mac78) & want
    if (len(eleven), len(want - eleven)) != SMOKE1_SPLIT or set(mac78) - want:
        gates["complete"].append(f"the Mac smoke record splits {len(eleven)} / {len(want - eleven)} (games outside "
                                 f"s1 {SMOKE.start}-{SMOKE[-1]}: {len(set(mac78) - want)}), not {SMOKE1_SPLIT}")
    return mac78, macrr


def linux_smoke(platform: str, what: str) -> None:
    if platform != SMOKE_PLATFORM:
        raise Refused(f"{what} is the Linux cross-machine smoke against the Mac references: --platform {platform}")


def smoke1_receipt(a) -> dict:
    """Smoke 2's prerequisite: smoke 1's PASS receipt on Linux at the build head, by path and logged sha256."""
    try:
        return rsp.round28_receipt(a.smoke1_receipt, a.smoke1_receipt_sha256, "smoke1", a.build_head,
                                   platform=SMOKE_PLATFORM)
    except SystemExit as e:
        raise Refused(f"smoke 2 needs smoke 1's Linux PASS receipt: {e}") from None


def smoke1_control_failures(couts: list[dict], ctrl: dict, bound) -> list[str]:
    """Smoke 2's 20 original control games (s1 963000-963019) come from the out smoke 1's receipt binds."""
    sha = {o["path"]: o["sha256"] for o in couts}
    return [f"copy 1 deal {d}: control game from {g['file']} (sha256 {str(sha.get(g['file']))[:16]}), not smoke 1's "
            f"out {str(bound)[:16]}"
            for d in SMOKE if (g := ctrl.get((1, d))) is not None and sha.get(g["file"]) != bound]


def cmd_smoke1(a) -> int:
    """Smoke 1 (plan section 4): LH2RR78AOa4 s1 963000-963019 on Linux at the build head; the 11 Mac smoke-treatment
    pairs equal the Mac record, the other 9 the archived Mac LH2RRAOa4 smoke control on every gameplay stream. On PASS
    the smoke1 receipt binding the platform and the out (B1 on smoke deals and smoke 2 need it)."""
    linux_smoke(a.platform, "smoke 1")
    no_receipt_yet(a.out)
    gates = new_gates()
    mac78, macrr = smoke1_reference(a.pins, Path(a.archive).expanduser(), gates)
    run = [read_out(a.run)]
    want = {(1, d) for d in SMOKE}
    lin = arm_checks(run, CTRL, want, a.build_head, "smoke", a.platform, gates)
    eleven = set(mac78) & want
    if not gates["streams"]:                          # stream presence before any content compare
        gates["identity"] += identity_failures(mac78, lin, eleven)
        gates["identity"] += identity_failures(macrr, lin, want - eleven)
    st = status_of(gates)
    doc = {"tool": "round28_check smoke1", "status": st, "gates": {g: not v for g, v in gates.items()},
           "gate_failures": gates, "pairs_vs_rr78_record": len(eleven), "pairs_vs_rr_control": len(want - eleven),
           "seconds_per_game": float(np.mean([g["seconds_per_game"] for g in lin.values()] or [0]))}
    write_doc(a.out, doc)
    print("\n".join(gate_lines(gates) + [f"smoke1: {len(lin)} games; {len(eleven)} vs the Mac RR78 record, "
                                         f"{len(want - eleven)} vs the Mac RR control; {st} -> {a.out}"]))
    if st != PASS:
        return 1
    write_receipt("smoke1", a.out, a.build_head, {"platform": SMOKE_PLATFORM, "control_sha256": run[0]["sha256"]}, run,
                  {"pins": sha256_file(resolve(a.pins))})
    return 0


def b1_measures_smoke(treat: dict) -> dict:
    return {"trigger_games": sum(1 for g in treat.values() if g.get("b1_log")),
            "b1_trades": sum(_i(g["row"].get("b1_swaps"), 0) for g in treat.values()),
            "b1_rerolls": sum(_i(g["row"].get("b1_rerolls"), 0) for g in treat.values())}


def smoke2_pairs(route: str, supplement: bool) -> set[tuple[int, int]]:
    """The exact (copy, deal) set of a B1 smoke: smoke 2 is s1 on 963000-963019, with the paired supplement s2 and s3
    on 963020-963059 when it was run; the Stage 2 smoke is s1 on 976200-976219."""
    if route == "stage2":
        if supplement:
            raise Refused("the Stage 2 smoke has no supplement")
        return {(1, d) for d in SMOKE2}
    return {(1, d) for d in SMOKE} | ({(k, d) for k in SUPPLEMENT_COPIES for d in SUPPLEMENT} if supplement else set())


def cmd_smoke2(a) -> int:
    """Smoke 2 (B1 on smoke deals; plan section 4) or the Stage 2 smoke (976200-976219, --route stage2, under the
    logged sizing record): the B1 arm on the route's exact pair set against its control at the same head, all gates;
    smoke 2 needs at least one executed B1 trade. On PASS (and, for smoke 2, coverage) the smoke2 / stage2-smoke
    receipt (Stage 1a / measured Stage 2 chunks need it). Smoke 2 runs on Linux after smoke 1's Linux PASS, its 20
    original control games from smoke 1's out."""
    no_receipt_yet(a.out)
    want = smoke2_pairs(a.route, a.supplement)
    s1 = None
    if a.route == "smoke":
        linux_smoke(a.platform, "smoke 2")
        s1 = smoke1_receipt(a)
    gates = new_gates()
    couts, touts = outs_of(a.control), outs_of(a.treatment)
    sz_sha = None
    if a.route == "stage2":
        if not (a.sizing and a.sizing_sha256):
            raise Refused("--route stage2: the Stage 2 smoke is checked under the logged sizing record (--sizing, "
                          "--sizing-sha256)")
        sz, sz_sha = sizing_doc(a.sizing, a.sizing_sha256)
        stage2_deals(sz)
        platform_refusal(a.platform, a)
        gates["pins"] += sizing_ref_failures(couts + touts, sz_sha)
    ctrl = arm_checks(couts, CTRL, want, a.build_head, a.route, a.platform, gates)
    if s1 is not None:
        gates["pins"] += smoke1_control_failures(couts, ctrl, (s1.get("binds") or {}).get("control_sha256"))
    treat = arm_checks(touts, TREAT, want, a.build_head, a.route, a.platform, gates)
    if len({canonical(o["manifest"].get("deps")) for o in couts + touts}) > 1:
        gates["pins"].append("control and B1 outs carry different dependency sets")
    pair_gates(gates, ctrl, treat, want)
    st = status_of(gates)
    m = b1_measures_smoke(treat)
    doc = {"tool": "round28_check smoke2", "status": st, "gates": {g: not v for g, v in gates.items()},
           "gate_failures": gates, "route": a.route, "supplement": bool(a.supplement), "pairs": len(want), **m,
           "covered": m["b1_trades"] >= 1 or a.route == "stage2",       # trade coverage: smoke 2 only
           "seconds_per_game": {CTRL: float(np.mean([g["seconds_per_game"] for g in ctrl.values()] or [0])),
                                TREAT: float(np.mean([g["seconds_per_game"] for g in treat.values()] or [0]))}}
    write_doc(a.out, doc)
    print("\n".join(gate_lines(gates) + [f"smoke2 route {a.route}{' + supplement' if a.supplement else ''} "
                                         f"({len(want)} pairs): trigger games {m['trigger_games']}, B1 trades "
                                         f"{m['b1_trades']}, B1 rerolls {m['b1_rerolls']}; {st}"
                                         f"{'' if doc['covered'] else ' (no B1 trade: supplement)'} -> {a.out}"]))
    if st != PASS or not doc["covered"]:
        return 1
    gate, binds = ("stage2-smoke", {"sizing_sha256": sz_sha}) if a.route == "stage2" else \
        ("smoke2", {"supplement": bool(a.supplement)})
    write_receipt(gate, a.out, a.build_head, binds, couts + touts,
                  {} if s1 is None else {"smoke1_receipt": a.smoke1_receipt_sha256})
    return 0


# ------------------------------------------------------------------------------------------------ Stage 1
def stage1_inputs(a) -> tuple[dict, dict[int, list[int]], str, dict]:
    """(Mac record, the rebuilt list, the list file's sha256, gates) after checking the list file equals the rebuilt
    list."""
    gates = new_gates()
    th: dict = {}
    jobs = load_pinned(a.pins, Path(a.archive).expanduser(), RAW_OUTS, th)
    mac, dup = games_of(jobs, CTRL)
    gates["complete"] += dup
    gates["streams"] += stream_failures("Mac record", [(f, j) for f, j in jobs if j.get("arm") == CTRL])
    gates["pins"] += [f"Mac record: {x}" for x in pin_failures(mac, "mac", th.get)]   # each platform's wheel apart
    lists, parts = stage1_lists(mac)
    gates["complete"] += set_failures("pool vs the facts TSVs", tsv_pairs(), parts["pool"])
    parsed, sha = parse_list(a.list)
    gates["complete"] += set_failures("the list file vs the rebuilt Stage 1 list", keyset(lists), keyset(parsed))
    if resolve(a.list).read_text() != list_text(lists):
        gates["complete"].append("the list file's bytes are not the rebuilt list's text")
    return mac, lists, sha, gates


def cmd_identity_1a(a) -> int:
    """Stage 1a's identity gate (plan section 4): each Linux RR78 rerun equals its Mac record end to end. On PASS the
    identity-1a receipt bound to the list (Stage 1b needs it)."""
    no_receipt_yet(a.out)
    mac, lists, sha, gates = stage1_inputs(a)
    outs = outs_of(a.rerun)
    gates["complete"] += list_file_failures(outs, sha, "Stage 1 list")
    rerun = arm_checks(outs, CTRL, keyset(lists), a.build_head, "stage1", a.platform, gates)
    if not gates["streams"]:                          # stream presence before any content compare
        gates["identity"] += identity_failures(mac, rerun, keyset(lists))
    st = status_of(gates)
    doc = {"tool": "round28_check identity-1a", "status": st, "gates": {g: not v for g, v in gates.items()},
           "gate_failures": gates, "pairs": len(keyset(lists)), "list_sha256": sha,
           "mismatching_pairs": sorted({_redact(x) for x in gates["identity"]})}
    write_doc(a.out, doc)
    print("\n".join(gate_lines(gates) + [f"identity-1a: {len(rerun)} reruns of {len(keyset(lists))} pairs; "
                                         f"list sha256 {sha}; {st} -> {a.out}"]))
    if st != PASS:
        return 1
    write_receipt("identity-1a", a.out, a.build_head, {"list_sha256": sha}, outs, {"pins": sha256_file(resolve(a.pins))})
    return 0


def cmd_chunk(a) -> int:
    """One finished job out, validity only (plan section 4, no interim looks): gates 1-3 and each game's own gates;
    a failing game is printed as (gate, copy, deal) only."""
    arm = CTRL if a.arm == "control" else TREAT
    if a.list:
        lists, sha = parse_list(a.list)
        want = keyset(lists)
    else:
        sha, want = None, {(k, d) for k in a.copies for d in range(a.deals[0], a.deals[0] + a.deals[1])}
    outs = outs_of(a.outs)
    gates = new_gates()
    if sha is not None:
        gates["complete"] += list_file_failures(outs, sha, "--list")
    games = arm_checks(outs, arm, want, a.build_head, a.route, a.platform, gates)
    st = status_of(gates)
    print("\n".join(gate_lines(gates, redact=True) + [f"chunk {a.arm} {a.route}: {len(games)} games of {len(want)} "
                                                      f"expected; outs {[o['sha256'][:16] for o in outs]}; {st}"]))
    return 0 if st == PASS else 1


def deal_values(diff: dict, copies, deals) -> tuple[np.ndarray, np.ndarray]:
    """(per deal the copy-mean of the zero-filled win difference, per deal the integer net flips)."""
    m = np.array([[diff.get((k, d), 0) for d in deals] for k in copies], dtype=float)
    return m.mean(axis=0), m.sum(axis=0).astype(int)


def interval(v: np.ndarray) -> dict:
    n = len(v)
    sd = float(v.std(ddof=1)) if n > 1 else 0.0
    m, hw = float(v.mean()), Z95 * (float(v.std(ddof=1)) if n > 1 else 0.0) / math.sqrt(n)
    return {"n": n, "P": m, "sd": sd, "lower": m - hw, "upper": m + hw, "nonzero_deals": int((v != 0).sum())}


def sign_flip(net) -> dict:
    """Plan section 7's sign-flip p over deals (module docstring)."""
    x = np.array([int(v) for v in net if int(v) != 0], dtype=np.int64)
    m, tot = len(x), int(x.sum())
    S = abs(tot)
    if m == 0:
        return {"S": 0, "sum": 0, "m": 0, "p": 1.0, "exact": True}
    if m <= FLIP_EXACT_MAX:
        hits = 0
        for start in range(0, 2 ** m, 1 << 16):
            idx = np.arange(start, min(2 ** m, start + (1 << 16)), dtype=np.int64)
            signs = ((idx[:, None] >> np.arange(m)) & 1) * 2 - 1
            hits += int((np.abs(signs @ x) >= S).sum())
        return {"S": S, "sum": tot, "m": m, "p": hits / 2 ** m, "exact": True}
    rng = np.random.default_rng(FLIP_SEED)
    hits = 0
    for start in range(0, FLIP_DRAWS, FLIP_BATCH):
        signs = np.where(rng.random((min(FLIP_BATCH, FLIP_DRAWS - start), m)) < 0.5, 1, -1)
        hits += int((np.abs(signs @ x) >= S).sum())
    return {"S": S, "sum": tot, "m": m, "p": (1 + hits) / (1 + FLIP_DRAWS), "exact": False,
            "draws": FLIP_DRAWS, "rng": f"default_rng({FLIP_SEED}).random((draws, m)) < 0.5"}


def flip_text(f: dict) -> str:
    return f"p {f['p']:.4g} (S {f['S']}, m {f['m']}, {'exact' if f['exact'] else 'Monte Carlo'})"


def boss_of(game: dict) -> str:
    b = [x for x in game.get("blinds", []) if _i(x.get("ante")) == EXIT_ANTE and x.get("slot") == "Boss"]
    return b[0].get("blind_key", "") if b else ""


def boss_entry(game: dict) -> dict:
    b = [x for x in game.get("blinds", []) if _i(x.get("ante")) == EXIT_ANTE and x.get("slot") == "Boss"]
    return {"dollars": _i(b[0].get("entry_dollars")), "board": b[0].get("entry_board")} if b else {}


def kind_of(t: dict) -> str:
    """exposed (a B1 trade), reroll_only (B1 rerolls, no trade) or no_step."""
    r = t["row"]
    return "exposed" if _i(r.get("b1_swaps"), 0) else "reroll_only" if _i(r.get("b1_rerolls"), 0) else "no_step"


def failure_rate(treat: dict) -> dict:
    """B1's scorer failure rate over B1 eval rows: (current_fail + preflight_fail + scorer_fail) / (current_attempt +
    preflight_attempts), numerator and denominator printed; a zero denominator passes."""
    ev = [e for g in treat.values() for e in g.get("b1_log", []) if e.get("kind") == "eval"]
    return c21.failure_rate(ev)


def flips(diff: dict, keys) -> dict:
    keys = list(keys)
    return {"gains": sum(1 for x in keys if diff.get(x, 0) > 0), "losses": sum(1 for x in keys if diff.get(x, 0) < 0),
            "net": sum(diff.get(x, 0) for x in keys)}


def win_measures(ctrl: dict, treat: dict, copies, blocks: dict) -> dict:
    """P (pooled, per block, per copy), sign-flip p, net flips (pooled, per block, per copy, by kind, by boss)."""
    diff = {key: int(t["row"]["won"]) - int(ctrl[key]["row"]["won"]) for key, t in treat.items()}
    all_deals = [d for rng in blocks.values() for d in rng]
    v, net = deal_values(diff, copies, all_deals)
    out = {"P": {**interval(v), "sign_flip": sign_flip(net)}, "blocks": {}, "copies": {},
           "flips": flips(diff, diff)}
    for b, rng in blocks.items():
        vb, nb = deal_values(diff, copies, list(rng))
        out["blocks"][b] = {**interval(vb), "sign_flip": sign_flip(nb),
                            "flips": flips(diff, [x for x in diff if x[1] in rng])}
    for k in copies:                                  # per copy: its zero-filled integer differences by deal
        nk = np.array([diff.get((k, d), 0) for d in all_deals], dtype=int)
        out["copies"][str(k)] = {**interval(nk.astype(float)), "sign_flip": sign_flip(nk),
                                 "flips": flips(diff, [x for x in diff if x[0] == k])}
    kinds = collections.defaultdict(list)
    bosses = collections.defaultdict(list)
    for key, t in treat.items():
        kinds[kind_of(t)].append(key)
        bosses[boss_of(ctrl[key]) or "-"].append(key)
    out["by_kind"] = {kd: {"pairs": len(v_), **flips(diff, v_)} for kd, v_ in sorted(kinds.items())}
    out["by_boss"] = {b: {"pairs": len(v_), **flips(diff, v_)} for b, v_ in sorted(bosses.items())}
    out["reroll_only_flips"] = [{"copy": k, "deal": d, "diff": diff[(k, d)], "control": boss_entry(ctrl[(k, d)]),
                                 "b1": boss_entry(treat[(k, d)])}
                                for (k, d) in sorted(kinds.get("reroll_only", [])) if diff[(k, d)]]
    out["s1"] = interval(v)["sd"]
    return out


def mechanism(ctrl: dict, treat: dict, copies) -> dict:
    stops, looks, spend, bought, sold = collections.Counter(), [], 0, collections.Counter(), collections.Counter()
    by_look = collections.Counter()
    cash = {"control": [], "b1": []}
    trades = {str(k): 0 for k in copies}
    for (k, d), t in treat.items():
        log = t.get("b1_log", [])
        if not log:
            continue
        ev = [e for e in log if e.get("kind") == "eval"]
        stops[log[0].get("firing_stop")] += 1
        looks.append(len(ev))
        spend += _i(log[0].get("firing_spend"), 0)
        for e in ev:
            if e.get("outcome") == "swap" and log[0].get("firing_stop") == "b1_swap":
                trades[str(k)] += 1
                by_look["first_look" if e is ev[0] else "after_reroll"] += 1
                bought[e.get("buy_key")] += 1
                sold[e.get("sell_key")] += 1
        cash["control"].append(boss_entry(ctrl[(k, d)]).get("dollars"))
        cash["b1"].append(boss_entry(t).get("dollars"))
    q = lambda v: {"n": len(v), "median": float(np.median(v)) if v else None,  # noqa: E731
                   "mean": float(np.mean(v)) if v else None}
    return {"firings": sum(stops.values()), "looks": q(looks), "spend": spend, "stops": dict(stops),
            "trades": sum(trades.values()), "trades_per_copy": trades, "trades_by_look": dict(by_look),
            "cash_at_boss_entry": {kk: q([x for x in v if x is not None]) for kk, v in cash.items()},
            "bought": dict(bought), "sold": dict(sold), "scorer_failure": failure_rate(treat)}


def phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def sizing(s1: float) -> dict:
    """Plan section 7 condition 5 and Q4b."""
    n_star = N_COEF * (S_MARGIN * s1) ** 2 / TARGET ** 2
    raw = math.ceil(n_star - 1e-9)
    n = max(N_MIN, -(-raw // N_STEP) * N_STEP)
    n_run = min(n, N_RUN_MAX)
    power = 1.0 if n_star <= 0 else phi(math.sqrt(N_COEF * N_RUN_MAX / n_star) - Z95)
    return {"s1": s1, "N_star": n_star, "N": n, "N_run": n_run, "power_at_2000": power,
            "power_note": "nominal power at +0.20 points for 2,000 deals: Phi(sqrt(7.85 x 2000 / N*) - 1.96)"}


def go_rule(gates_ok: bool, W: dict, M: dict, sz: dict) -> dict:
    tp = M["trades_per_copy"]
    proj = {k: v * sz["N_run"] / N_PILOT for k, v in tp.items()}
    fr = M["scorer_failure"]
    conds = {"1_gates": gates_ok,
             "2_net_flips": W["flips"]["net"] >= NET_FLIPS_MIN,
             "3_trades": M["trades"] >= TRADES_POOLED_MIN and all(v >= TRADES_COPY_MIN for v in tp.values())
             and all(v >= TRADES_PROJECTED_MIN for v in proj.values()),
             "4_scorer": fr["attempts"] == 0 or fr["failures"] <= FAIL_MAX * fr["attempts"]}
    return {"go": all(conds.values()), "conditions": conds, "projected_trades_per_copy": proj}


def write_doc(path, doc: dict) -> Path:
    p = caller_output(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s10.text_json(doc))
    return p


def official(name: str) -> Path:
    return OFFICIAL_DIR / name


def caller_output(path) -> Path:
    """A caller-selected report or list path, refused when it is one of the three official readouts (Sol r2
    should-fix: only stage1 and stage2 create those, exclusively)."""
    p = resolve(path)
    if p.resolve() in {official(n).resolve() for n in (STAGE1_READOUT, SIZING_RECORD, STAGE2_READOUT)}:
        raise Refused(f"{rel(p)} is an official readout path, written only by stage1 / stage2")
    return p


def refuse_existing(*names: str) -> None:
    if done := [rel(official(n)) for n in names if official(n).exists()]:
        raise Refused(f"{done} exist: an official readout is written once")


def create_once(*named: tuple[str, dict]) -> list[Path]:
    """Official readouts at their fixed destinations, each created exclusively; every document is serialized before
    the first file is created."""
    texts = [(official(n), s10.text_json(doc)) for n, doc in named]
    for p, text in texts:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "x") as f:
            f.write(text)
    return [p for p, _ in texts]


def write_diagnosis(tool: str, doc: dict) -> Path:
    """A failed readout's diagnosis (gates, or Stage 2's scorer failures; no measure), stamped so it never takes the
    official destination."""
    import time
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    p = OFFICIAL_DIR / "diagnosis" / f"{tool}_{stamp}_{time.perf_counter_ns() % 10**6:06d}.json"
    return write_doc(p, doc)


def receipt_path(report) -> Path:
    """A gate's receipt sits beside its report: smoke1.json -> smoke1.receipt.json."""
    p = resolve(report)
    return p.with_name(p.stem + ".receipt.json")


def no_receipt_yet(report) -> None:
    caller_output(report)
    if receipt_path(report).exists():
        raise Refused(f"{rel(receipt_path(report))} exists: a gate's receipt is written once (give a new --out)")


def write_receipt(gate: str, report, head: str, binds: dict, outs: list[dict], inputs: dict) -> Path:
    """The gate's receipt, written only on its PASS and only by this tool, created exclusively beside the report:
    gate, PASS, the build head, the hashes it binds, the outs and the sha256 of every input. rust_shop_panel's Round 28
    precheck (rust_shop_panel.round28_receipt) needs it, by path and logged sha256, for the route the gate opens."""
    rp, rep = receipt_path(report), resolve(report)
    doc = {"tool": RECEIPT_TOOL, "gate": gate, "status": PASS, "build_head": head, "binds": binds,
           "outs": [o["path"] for o in outs], "inputs": {**inputs, "outs": [o["sha256"] for o in outs]},
           "report": rel(rep), "report_sha256": sha256_file(rep)}
    with open(rp, "x") as f:
        f.write(s10.text_json(doc))
    print(f"receipt {gate} -> {rel(rp)} sha256 {sha256_file(rp)}")
    return rp


def cmd_stage1(a) -> int:
    """Stage 1 readout, run once (plan sections 4, 5 and 7): gates 1-7, then the measures, the go rule and the sizing
    record, created once at their fixed destinations (OFFICIAL_DIR). On a gate failure: gates only, INVALID EVIDENCE,
    in a diagnosis file (the official destinations stay free)."""
    refuse_existing(STAGE1_READOUT, SIZING_RECORD)
    mac, lists, sha, gates = stage1_inputs(a)
    want = keyset(lists)
    routs, bouts = outs_of(a.rerun), outs_of(a.b1)
    gates["complete"] += list_file_failures(routs + bouts, sha, "Stage 1 list")
    rerun = arm_checks(routs, CTRL, want, a.build_head, "stage1", a.platform, gates)
    b1 = arm_checks(bouts, TREAT, want, a.build_head, "stage1", a.platform, gates)
    if len({canonical(o["manifest"].get("deps")) for o in routs + bouts}) > 1:
        gates["pins"].append("rerun and B1 outs carry different dependency sets")
    if not gates["streams"]:                          # stream presence before any content compare
        gates["identity"] += identity_failures(mac, rerun, want)
    pool = stage1_lists(mac)[1]["pool"]
    for key in sorted(want & set(rerun)):
        if (key in pool) != is_trigger(rerun[key]):
            gates["prefix"].append(f"copy {key[0]} deal {key[1]}: the rerun's trigger disagrees with the pool")
    pair_gates(gates, rerun, b1, want)
    st = status_of(gates)
    R = {"tool": STAGE1_TOOL, "status": st, "gates": {g: not v for g, v in gates.items()}, "gate_failures": gates,
         "list_sha256": sha, "inputs": {"pins": sha256_file(resolve(a.pins)), "rerun": [o["sha256"] for o in routs],
                                        "b1": [o["sha256"] for o in bouts]}}
    lines = gate_lines(gates)
    if st != PASS:                                    # no interim looks: (gate, copy, deal) only; details in diagnosis
        dp = write_diagnosis("stage1", R)
        print("\n".join(gate_lines(gates, redact=True) + [f"stage1: {INVALID} -> {rel(dp)} (no measures, no sizing "
                                                          f"record; failure details in the diagnosis)"]))
        return 1
    world_ctrl = {key: g for key, g in rerun.items()}
    W = win_measures(world_ctrl, b1, COPIES, BLOCKS)
    M = mechanism(world_ctrl, b1, COPIES)
    sz = sizing(W["s1"])
    G = go_rule(True, W, M, sz)
    secs = {CTRL: float(np.mean([g["seconds_per_game"] for g in rerun.values()])),
            TREAT: float(np.mean([g["seconds_per_game"] for g in b1.values()]))}
    rec = {"tool": SIZING_TOOL, "go": G["go"], "conditions": G["conditions"], "s1": sz["s1"], "N_star": sz["N_star"],
           "N": sz["N"], "N_run": sz["N_run"], "power_at_2000": sz["power_at_2000"], "power_note": sz["power_note"],
           "pilot_trades_per_copy": M["trades_per_copy"], "projected_trades_per_copy": G["projected_trades_per_copy"],
           "deals": [EXPERIMENT.start, EXPERIMENT.start + sz["N_run"]], "smoke": [SMOKE2.start, SMOKE2.stop],
           "provisional_mac_hours": [round(r * sz["N_run"] / 100, 2) for r in MAC_HOURS_PER_100],
           "hours_note": "Round 27's Mac rate 0.83-1.07 h per 100 deals (plan sections 7 and 10); the frozen skip rule "
                         "(trigger + illegal + 10% of other exit-23 firings) adds about 5% of control pairs to B1 jobs",
           "linux_seconds_per_game": secs, "readout_inputs": R["inputs"], "list_sha256": sha}
    R.update(measures={"wins": W, "mechanism": M}, sizing=rec, go=G)
    sp, rp = create_once((SIZING_RECORD, rec), (STAGE1_READOUT, R))
    P = W["P"]
    lines += [f"P1 {P['P']:+.5f} [{P['lower']:+.5f}, {P['upper']:+.5f}] over {P['n']} deals; non-zero deals "
              f"{P['nonzero_deals']}; sign-flip p {P['sign_flip']['p']:.4g} (S {P['sign_flip']['S']}, m "
              f"{P['sign_flip']['m']}, {'exact' if P['sign_flip']['exact'] else 'Monte Carlo'})",
              "per block " + ", ".join(f"{b}: {x['P']:+.5f} [{x['lower']:+.5f}, {x['upper']:+.5f}] flips {x['flips']}"
                                      for b, x in W["blocks"].items()),
              "per block sign-flip " + ", ".join(f"{b}: {flip_text(x['sign_flip'])}" for b, x in W["blocks"].items()),
              "per copy " + ", ".join(f"{k}: {x['P']:+.5f} [{x['lower']:+.5f}, {x['upper']:+.5f}] non-zero deals "
                                      f"{x['nonzero_deals']} sign-flip {flip_text(x['sign_flip'])} flips {x['flips']}"
                                      for k, x in W["copies"].items()),
              f"net flips {W['flips']}; by kind {W['by_kind']}",
              f"B1 trades {M['trades']} {M['trades_per_copy']}; stops {M['stops']}; scorer failures "
              f"{M['scorer_failure']['failures']} / {M['scorer_failure']['attempts']}",
              f"go {G['go']} {G['conditions']}; s1 {sz['s1']:.5f}, N {sz['N']} (N* {sz['N_star']:.0f}), N_run "
              f"{sz['N_run']}, power at 2000 {sz['power_at_2000']:.3f}",
              f"sizing record -> {rel(sp)} sha256 {sha256_file(sp)}"]
    print("\n".join(lines + [f"stage1: {PASS} -> {rel(rp)}"]))
    return 0


# ------------------------------------------------------------------------------------------------ Stage 2
def stage2_deals(sz: dict) -> range:
    """The measured deals of a go sizing record (rust_shop_panel.round28_n_run, the panel's own check)."""
    try:
        n_run = rsp.round28_n_run(sz)
    except SystemExit as e:
        raise Refused(f"no Stage 2: {e}") from None
    return range(EXPERIMENT.start, EXPERIMENT.start + n_run)


def sizing_doc(path, logged: str) -> tuple[dict, str]:
    """(the sizing record, its sha256) from one read; its sha256 must be the logged one."""
    sz, sha = s10.load_doc(resolve(path), SIZING_TOOL)
    if sha != logged:
        raise Refused(f"{path}: sha256 {sha} is not the logged sizing record {logged}")
    return sz, sha


def sizing_ref_failures(outs: list[dict], sha: str) -> list[str]:
    """Every contributing out was launched under the logged sizing record (its manifest's inputs)."""
    return [f"{o['path']}: launched under sizing record {((o['manifest'].get('inputs') or {}).get('sizing_sha256'))!r}, "
            f"not the logged {sha[:16]}" for o in outs
            if (o["manifest"].get("inputs") or {}).get("sizing_sha256") != sha]


def platform_refusal(platform: str, a) -> None:
    """Stage 2 runs on the Mac; Linux only with a logged amendment (plan section 7, Machines)."""
    if platform == "mac":
        return
    path, sha = getattr(a, "amendment", None), getattr(a, "amendment_sha256", None)
    if not (path and sha):
        raise Refused(f"Stage 2 on {platform}: only with a logged amendment (--amendment FILE --amendment-sha256 SHA)")
    raw = resolve(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha or json.loads(raw).get(AMENDMENT_KEY) is not True:
        raise Refused(f"{path}: not the logged amendment {sha[:16]} authorizing Stage 2 on Linux ({AMENDMENT_KEY!r})")


def aligned_chunks(starts_n: list[tuple[int, int]], deals: range) -> list[str]:
    """Stage 2's counted chunks are exactly the aligned 50-deal partition of the measured deals, each once."""
    want = [(s, N_STEP) for s in range(deals.start, deals.stop, N_STEP)]
    return [] if sorted(starts_n) == want else \
        [f"counted chunks {sorted(starts_n)[:4]}... are not the aligned {N_STEP}-deal partition of "
         f"{deals.start}-{deals[-1]} ({len(want)} chunks)"]


def control_checks(cout: dict, deals, copies, head: str, platform: str, gates: dict, sizing_sha: str) -> dict:
    """A chunk's control, fully validated (completeness, streams, pins, manifest, firing completeness, termination,
    accounting, launched under the logged sizing record) before any list is derived."""
    gates["pins"] += sizing_ref_failures([cout], sizing_sha)
    return arm_checks([cout], CTRL, {(k, d) for k in copies for d in deals}, head, "stage2", platform, gates)


def stage2_smoke_receipt(a, sizing_sha: str) -> dict:
    """A measured chunk's prerequisite: the Stage 2 smoke's PASS receipt at the build head on this sizing record."""
    try:
        return rsp.round28_receipt(a.stage2_smoke_receipt, a.stage2_smoke_receipt_sha256, "stage2-smoke", a.build_head,
                                   sizing_sha256=sizing_sha)
    except SystemExit as e:
        raise Refused(f"a measured chunk's list needs the Stage 2 smoke's PASS receipt: {e}") from None


def cmd_lists_2(a) -> int:
    """Stage 2's list of one chunk from its validated control (plan section 7, Lists). A measured chunk needs the
    Stage 2 smoke receipt its control was launched under; on PASS it gets a stage2-chunk receipt beside the list,
    which its B1 launch needs (Sol r2 finding 2)."""
    caller_output(a.out)
    sz, sz_sha = sizing_doc(a.sizing, a.sizing_sha256)
    exp = stage2_deals(sz)
    platform_refusal(a.platform, a)
    deals = range(a.deals[0], a.deals[0] + a.deals[1])
    smoke = list(deals) == list(SMOKE2)
    if not (smoke or (len(deals) == N_STEP and rsp.round28_chunk(deals, len(exp)) == deals.start)):
        raise Refused(f"--deals {deals.start}+{len(deals)} is neither the smoke {SMOKE2.start} 20 nor one aligned "
                      f"{N_STEP}-deal chunk of {exp.start}-{exp[-1]}")
    smk = None
    if not smoke:
        no_receipt_yet(a.out)
        smk = stage2_smoke_receipt(a, sz_sha)
    copies = (1,) if smoke else COPIES
    gates = new_gates()
    co = read_out(a.control)
    ctrl = control_checks(co, deals, copies, a.build_head, a.platform, gates, sz_sha)
    if smk is not None and (co["manifest"].get("inputs") or {}).get("receipt_sha256") != a.stage2_smoke_receipt_sha256:
        gates["pins"].append(f"{co['path']}: launched under receipt "
                             f"{(co['manifest'].get('inputs') or {}).get('receipt_sha256')!r}, not the Stage 2 smoke's")
    if status_of(gates) != PASS:
        print("\n".join(gate_lines(gates, redact=True) + ["lists-2: INVALID control (no list written)"]))
        return 1
    lists = {1: list(deals)} if smoke else stage2_list(ctrl, copies, deals)
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(list_text(lists))
    n = sum(len(v) for v in lists.values())
    print("\n".join(gate_lines(gates) + [f"lists-2 {deals.start}+{len(deals)}: "
                                         f"{', '.join(f'copy {k} {len(v)}' for k, v in lists.items())} -> {rel(out)} "
                                         f"sha256 {sha256_file(out)}" + ("; empty: zero B1 games expected, no B1 job"
                                                                         if n == 0 else "")]))
    if smk is not None:
        write_receipt("stage2-chunk", out, a.build_head, {"machine": a.platform, "sizing_sha256": sz_sha,
                                                          "chunk_start": deals.start, "control_sha256": co["sha256"],
                                                          "list_sha256": sha256_file(out)},
                      [co], {"stage2_smoke_receipt": a.stage2_smoke_receipt_sha256})
    return 0


def read_schedule(path) -> list[dict]:
    rows = list(csv.DictReader(open(resolve(path)), delimiter="\t"))
    cols = ("chunk", "start", "n", "machine", "control_out", "treatment_out", "list_sha256", "status")
    if not rows or any(c not in rows[0] for c in cols):
        raise Refused(f"{path}: columns {cols} needed")
    if bad := [r["status"] for r in rows if r["status"] not in (*COUNTED, *NOT_COUNTED)]:
        raise Refused(f"{path}: unknown status words {bad}")
    return [r for r in rows if r["status"] in COUNTED]


def check_chunk(r: dict, head: str, gates: dict, sizing_sha: str) -> tuple[dict, dict]:
    """One schedule row (plan section 7, Gates): the validated control, its independently rebuilt list against the
    committed hash, then the B1 job on the same machine, wheel, head and sizing record (none for an empty list)."""
    deals = range(int(r["start"]), int(r["start"]) + int(r["n"]))
    co = read_out(r["control_out"])
    g = new_gates()
    ctrl = control_checks(co, deals, COPIES, head, r["machine"], g, sizing_sha)
    if status_of(g) != PASS:
        for x in GATES:
            gates[x] += [f"chunk {r['chunk']}: {m}" for m in g[x]]
        return ctrl, {}
    lists = stage2_list(ctrl, COPIES, deals)
    text = list_text(lists)
    if hashlib.sha256(text.encode()).hexdigest() != r["list_sha256"]:
        g["complete"].append("the committed list hash is not the rebuilt list's")
    treat = {}
    if not keyset(lists):
        if r["treatment_out"] != "-":
            g["complete"].append("an empty list but a B1 out")
    elif r["treatment_out"] == "-":
        g["complete"].append(f"no B1 out but {len(keyset(lists))} pairs to play")
    else:
        to = read_out(r["treatment_out"])
        g["complete"] += list_file_failures([to], r["list_sha256"], "committed chunk list")
        g["pins"] += sizing_ref_failures([to], sizing_sha)
        treat = arm_checks([to], TREAT, keyset(lists), head, "stage2", r["machine"], g)
        if canonical(to["manifest"].get("deps")) != canonical(co["manifest"].get("deps")):
            g["pins"].append("control and B1 dependency sets differ")
        pair_gates(g, ctrl, treat, keyset(lists))
    for x in GATES:
        gates[x] += [f"chunk {r['chunk']}: {m}" for m in g[x]]
    return ctrl, treat


def route_of(valid: bool, fr: dict, P: dict, flip: dict, trades: dict) -> str:
    """Plan section 7's routes, in order."""
    if not valid or (fr["attempts"] and fr["failures"] > FAIL_MAX * fr["attempts"]):
        return INVALID
    if P["upper"] < 0:
        return HURTS
    if P["lower"] > 0:
        ok = flip["p"] <= 0.05 and flip["sum"] > 0 and all(v >= STAGE2_TRADES_COPY for v in trades.values())
        return HELPS if ok else NS_POS
    return NS_INC


def cmd_stage2(a) -> int:
    """Stage 2 readout, run once (plan section 7): every counted chunk's gates, then the route, created once at its
    fixed destination. A gate failure or a scorer failure rate above 1% is INVALID EVIDENCE: a diagnosis file (the
    scorer numerator and denominator kept), exit 1, no measure."""
    refuse_existing(STAGE2_READOUT)
    sz, sz_sha = sizing_doc(a.sizing, a.sizing_sha256)
    deals = stage2_deals(sz)
    rows = sorted(read_schedule(a.schedule), key=lambda r: int(r["start"]))
    gates = new_gates()
    gates["complete"] += aligned_chunks([(int(r["start"]), int(r["n"])) for r in rows], deals)
    if len({r["machine"] for r in rows}) > 1:
        gates["pins"].append("chunks on more than one machine")
    for m in {r["machine"] for r in rows}:
        platform_refusal(m, a)
    ctrl, treat = {}, {}
    for r in rows:
        c, t = check_chunk(r, a.build_head, gates, sz_sha)
        ctrl.update(c)
        treat.update(t)
    st = status_of(gates)
    R = {"tool": STAGE2_TOOL, "status": st, "gates": {g: not v for g, v in gates.items()}, "gate_failures": gates,
         "N_run": len(deals), "sizing_sha256": sz_sha}
    lines = gate_lines(gates)
    if st != PASS:                                    # no interim looks: (gate, copy, deal) only; details in diagnosis
        R.update(route=INVALID)
        dp = write_diagnosis("stage2", R)
        print("\n".join(gate_lines(gates, redact=True) + [f"stage2: route {INVALID} -> {rel(dp)} (failure details in "
                                                          f"the diagnosis)"]))
        return 1
    fr = failure_rate(treat)
    if fr["attempts"] and fr["failures"] > FAIL_MAX * fr["attempts"]:   # route 1: the scorer ceiling, before any measure
        R.update(status=INVALID, route=INVALID, scorer_failure=fr)
        dp = write_diagnosis("stage2", R)
        print("\n".join(lines + [f"B1 scorer failures {fr['failures']} / {fr['attempts']} above {FAIL_MAX:.0%}",
                                 f"stage2: route {INVALID} -> {rel(dp)}"]))
        return 1
    W = win_measures(ctrl, treat, COPIES, {"E": deals})
    M = mechanism(ctrl, treat, COPIES)
    P, flip = W["P"], W["P"]["sign_flip"]
    route = route_of(True, M["scorer_failure"], P, flip, M["trades_per_copy"])
    R.update(measures={"wins": W, "mechanism": M}, route=route)
    (rp,) = create_once((STAGE2_READOUT, R))
    fr = M["scorer_failure"]
    print("\n".join(lines + [f"P2 {P['P']:+.5f} [{P['lower']:+.5f}, {P['upper']:+.5f}] over {P['n']} deals; non-zero "
                             f"deals {P['nonzero_deals']}; sign-flip p {flip['p']:.4g} (S {flip['S']}, sum {flip['sum']},"
                             f" m {flip['m']}, {'exact' if flip['exact'] else 'Monte Carlo'})",
                             f"B1 trades per copy {M['trades_per_copy']}; scorer failures {fr['failures']} / "
                             f"{fr['attempts']}{' (zero attempts)' if not fr['attempts'] else ''}",
                             f"stage2: route {route} -> {rel(rp)}"]))
    return 0


PANEL = range(100_000, 100_300)


def cmd_panel(a) -> int:
    """The descriptive 300-deal B1 panel after HELPS (plan section 8), validity only: the logged HELPS verdict; the
    out's manifest names it at the build head (route `panel`); every (copy, deal) of the three copies on
    100000-100299 once; streams, pins and each game's own gates. On PASS the `panel` receipt binding the verdict and the
    results file's sha256, which rust_shop_panel's `--record-from` needs to export the rows. Prints gates and counts."""
    no_receipt_yet(a.out)
    raw = resolve(a.verdict).read_bytes()
    if hashlib.sha256(raw).hexdigest() != a.verdict_sha256:
        raise Refused(f"{a.verdict}: sha256 is not the logged verdict {a.verdict_sha256[:16]}")
    v = json.loads(raw)
    if v.get("tool") != STAGE2_TOOL or v.get("route") != HELPS or v.get("status") != PASS:
        raise Refused(f"{a.verdict}: not a PASS Stage 2 readout with route HELPS")
    o = read_out(a.panel)
    gates = new_gates()
    if (o["manifest"].get("inputs") or {}).get("verdict_sha256") != a.verdict_sha256:
        gates["pins"].append(f"{o['path']}: launched under another verdict")
    games = arm_checks([o], TREAT, {(k, d) for k in COPIES for d in PANEL}, a.build_head, "panel", a.platform, gates)
    st = status_of(gates)
    write_doc(a.out, {"tool": "round28_check panel", "status": st, "gates": {g: not x for g, x in gates.items()},
                      "gate_failures": gates, "games": len(games), "results_sha256": o["sha256"]})
    print("\n".join(gate_lines(gates, redact=True) + [f"panel: {len(games)} B1 games of {3 * len(PANEL)}; results "
                                                      f"sha256 {o['sha256']}; {st} -> {a.out}"]))
    if st != PASS:
        return 1
    write_receipt("panel", a.out, a.build_head, {"verdict_sha256": a.verdict_sha256, "results_sha256": o["sha256"]},
                  [o], {"verdict": a.verdict_sha256})
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    plat = dict(choices=tuple(PLATFORM_ENGINES))
    x = sub.add_parser("lists-1")
    x.add_argument("--out", required=True)
    x.add_argument("--archive", default=str(ARCHIVE))
    x = sub.add_parser("smoke1")
    for f in ("--pins", "--run", "--build-head", "--out"):
        x.add_argument(f, required=True)
    x.add_argument("--archive", default=str(ARCHIVE))
    x.add_argument("--platform", default="linux", **plat)
    amend = ("--amendment", "--amendment-sha256")
    x = sub.add_parser("smoke2")
    x.add_argument("--control", nargs="+", required=True)
    x.add_argument("--treatment", nargs="+", required=True)
    x.add_argument("--supplement", action="store_true", help="smoke 2 with the paired supplement (s2, s3 on "
                   "963020-963059) played")
    for f in ("--build-head", "--out"):
        x.add_argument(f, required=True)
    x.add_argument("--route", choices=("smoke", "stage2"), default="smoke")
    x.add_argument("--platform", default="linux", **plat)
    for f in ("--sizing", "--sizing-sha256", *amend, "--smoke1-receipt", "--smoke1-receipt-sha256"):
        x.add_argument(f, default=None)
    x = sub.add_parser("identity-1a")
    for f in ("--pins", "--list", "--build-head", "--out"):
        x.add_argument(f, required=True)
    x.add_argument("--rerun", nargs="+", required=True)
    x.add_argument("--archive", default=str(ARCHIVE))
    x.add_argument("--platform", default="linux", **plat)
    x = sub.add_parser("chunk")
    x.add_argument("--arm", choices=("control", "b1"), required=True)
    x.add_argument("--outs", nargs="+", required=True)
    x.add_argument("--list", default=None)
    x.add_argument("--deals", nargs=2, type=int, default=None, metavar=("START", "N"))
    x.add_argument("--copies", nargs="+", type=int, default=list(COPIES))
    x.add_argument("--route", choices=("stage1", "stage2", "smoke"), required=True)
    x.add_argument("--build-head", required=True)
    x.add_argument("--platform", default="linux", **plat)
    x = sub.add_parser("stage1")
    for f in ("--pins", "--list", "--build-head"):
        x.add_argument(f, required=True)
    x.add_argument("--rerun", nargs="+", required=True)
    x.add_argument("--b1", nargs="+", required=True)
    x.add_argument("--archive", default=str(ARCHIVE))
    x.add_argument("--platform", default="linux", **plat)
    x = sub.add_parser("lists-2")
    for f in ("--control", "--sizing", "--sizing-sha256", "--build-head", "--out"):
        x.add_argument(f, required=True)
    x.add_argument("--deals", nargs=2, type=int, required=True, metavar=("START", "N"))
    x.add_argument("--platform", default="mac", **plat)
    for f in (*amend, "--stage2-smoke-receipt", "--stage2-smoke-receipt-sha256"):
        x.add_argument(f, default=None)
    x = sub.add_parser("stage2")
    for f in ("--schedule", "--sizing", "--sizing-sha256", "--build-head"):
        x.add_argument(f, required=True)
    for f in amend:
        x.add_argument(f, default=None)
    x = sub.add_parser("panel")
    for f in ("--panel", "--verdict", "--verdict-sha256", "--build-head", "--out"):
        x.add_argument(f, required=True)
    x.add_argument("--platform", default="mac", **plat)
    a = p.parse_args(argv)
    if a.cmd == "chunk" and (a.list is None) == (a.deals is None):
        p.error("chunk: give --list or --deals")
    cmd = {"lists-1": cmd_lists_1, "smoke1": cmd_smoke1, "smoke2": cmd_smoke2, "identity-1a": cmd_identity_1a,
           "chunk": cmd_chunk, "stage1": cmd_stage1, "lists-2": cmd_lists_2, "stage2": cmd_stage2,
           "panel": cmd_panel}[a.cmd]
    try:
        return cmd(a)
    except Refused as e:
        print("REFUSED: " + "; ".join(e.reasons))
        return 2


if __name__ == "__main__":
    sys.exit(main())
