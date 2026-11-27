"""Round 33 Step 1 run driver (round33/step1_prereg.md sections 3, 7, 8; round33/build_design.md "Driver and watchdog").

Two commands, both on one output folder OUT:

    python scripts/round33_run.py manifest --out OUT --kind fixture|I0 --arm ARM --workers W --time-cap S \
        --disk-cap B --deal-list FILE [--chunk-games 25]
    python scripts/round33_run.py manifest --out OUT --kind a|b1|b2 --arm ARM --workers W --i0-report R \
        [--mac-i0-report M] [--chunk-games 25]
    python scripts/round33_watchdog.py --out OUT --time-cap S --disk-cap B -- \
        python scripts/round33_run.py run --out OUT [--manifest-sha256 SHA] [--i0-report R [--mac-i0-report M]]

`manifest` writes OUT/manifest.json after the same admission `run` applies. Runs (a), (b1) and (b2) take their copies
and deals from the frozen rules; `fixture` and `I0` take an 'agent deal' list (`--deal-list`) and caps by hand. `run`
admits OUT's manifest against the model files, the code, the git trees and this host before any game, then plays every
listed game on W workers, resumable by game (rust_shop_panel.run_job's checkpoint), and writes OUT/results.json (the
list form finalize_panel.py reads) and OUT/done.json. Runs (a), (b1) and (b2) start only under round33_watchdog.py with
the manifest's caps.

**The I0 binding** (prereg 7 and 8; Sol r1 finding 6). An evidence run (a, b1, b2) is admitted only against the I0
report of its launch host (`--i0-report`, round33_i0.py's output), and on Linux also the Mac's (`--mac-i0-report`).
A report binds as `i0_price` says (build_design.md Interface v2 D, E): the complete frozen batch (the committed list's
hash, the blocking checks and the arm's own passing), made with plain Python from a clean tree at a commit whose git
trees (`git_trees`: scripts/, native/, tests/) are this run's, and at its code pins. The report is an index (Sol r3
finding 3): every number admission uses (roster, price, bytes, final write, coverage, W) is re-derived from the certified priced outputs in the report's own folder (`<folder>/<arm>`) and
must equal the report's. The manifest pins each report's sha256, each priced checkpoint-set hash and each priced
`done.json` hash. The
launch host's report must also have this host's id, this runtime's engine and deps (`runtime_env`, the
`identity.engine` and `identity.s26c.deps` a worker records) and the run's worker count W. An evidence launch needs a
clean tree itself, and no Round 33 process (admission or pool worker) runs under `python -O`. The caps are derived,
never given (GB = 10^9 bytes):

| Run | Mac time cap | Disk cap |
|---|---|---|
| (a) | 1800 s | 0.5 GB = 500,000,000 bytes |
| (b1) | 9000 s | 1.25 x the Mac report's bytes per game x 15,000 |
| (b2) | 5400 s | 1.25 x the Mac report's bytes per game x 7,500 |

**One launch per evidence kind** (fix4 property 1). A watched `run` of (a), (b1) or (b2) appends kind, OUT basename,
manifest sha256 and UTC time to the launch registry `round33_launches.tsv` beside OUT when it is admitted, before any
game (append-only, once per OUT). Admission, at `manifest` and at `run` alike, refuses a kind the registry already
lists under another OUT basename or manifest (a removed OUT is never launched again). An OUT that was only manifested
(never launched) is not listed, so a manifest may be replaced in a new OUT before launch (for example a new W). certify needs that
registry beside an evidence OUT, listing exactly this OUT for its kind: copy it along with OUT.

**Head binding by tree** (amendment A1.1, fix4 property 7). A manifest records the commit (`git`, for people) and the
git tree ids of scripts/, native/ and tests/ (`trees`); admission compares the trees, never the commit, and an I0
report's commit is compared by its trees too. A commit that changes none of the three (a log row) refuses neither
launch nor resume; the clean-tree rule still holds.

Cap fit (Interface v2 F), with the launch host's W, price p (worker-s per game), final write f (seconds for its priced
output of n games) and bytes per game: games x p / W + games x f / n <= the time cap, and games x bytes per game <= the
disk cap. On the Mac the time cap is the table's. On Linux (amendment A1 "Linux eligibility") the Mac fit must hold
first, at the Mac report's W, p, f and n (for (a) with no Mac report: games / (11/7.0 games/s) <= 1800 s); the Linux
time cap is floor(Mac cap x Mac games/s / Linux games/s), games/s = W / p on each host, and the Linux fit must hold
under it. Prices and bytes are read as exact decimals; the disk cap is floored. W > games, or fewer chunks than W, is
refused, so every run plays on its W workers.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import json
import os
import platform
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round33_watchdog as wd  # noqa: E402  (standard library only, like this module at import)

TOOL = "round33 step1"
ALL_ARMS = ("AO1C", "SHAO1C", "RAO1C", "RR78AO1C")
KIND_ARMS = {"a": ("SHAO1C",), "b1": ("RAO1C",), "b2": ("RR78AO1C",), "I0": ALL_ARMS, "fixture": ALL_ARMS}
EVIDENCE_KINDS = ("a", "b1", "b2")                    # the three runs: rule-built lists, started under the watchdog

#: round33/facts/step1_facts.md section 2.3: final.zip sha256 of the 15 Stage C P copies
MODEL_PINS = {
    "shop26c2p1_s1+ov2": "501157b2bb9cd9d7a39f6e3519faeff519a23a6a027faecdb769f6e664238ced",
    "shop26c2p1_s2+ov2": "b7634714a2bd845c2ca73f20349fc8afd88a7078b74993f1e76143a45e94654e",
    "shop26c2p1_s3+ov2": "ff72003af1cc6a644bc1bb994b9bc76f9e51228d8f044ec60ff1e2ea1d47ae7b",
    "shop26c2p2_s1+ov2": "76cf9dc67b567b27872e6be12fbd18698a282b3a01ee4eaa7e1454f72edaf0a8",
    "shop26c2p2_s2+ov2": "76040d19414e320ad8ad55a1d06756c8ce4945c24dcb18791281623d0e152f76",
    "shop26c2p2_s3+ov2": "cf17d4da4ae0aeb2db5916804212d2d80a64133b02c71ee555e5b37a70b68f61",
    "shop26c2p3_s1+ov2": "f8b4b9dcc1646a1dece904d3c750f4836449d149d24e67dea6411c78ce3cc9fc",
    "shop26c2p3_s2+ov2": "21d857316e0e8c6d6ec8494bc7b0ca5340e9e2ff1765c7be88151e43fdd9a798",
    "shop26c2p3_s3+ov2": "409ccc55c2ae0a3fe3050f9d655863ebc2900cd74bfabf74131e7b855927d9c3",
    "shop26c2p4_s1+ov2": "66adf8eb4e7e77ad07df3ed36c3775c3e5197aa7f5b7042efa508672ea4e30aa",
    "shop26c2p4_s2+ov2": "b2d18d366e221b39422e21e60aa4b2148d02d4558ba44df3e144e38ae4b23903",
    "shop26c2p4_s3+ov2": "14953328410a0dd71378719d4112773675e88ea8b69f29ea1ef17caa8d1de5ff",
    "shop26c2p5_s1+ov2": "b08a1e91ad10369d8f85f743f7d43f6000377ffba290d5aeef4d27fdf3580fea",
    "shop26c2p5_s2+ov2": "ddf70330948bb76d094cd344b0326f663e38824e8df28a0c011b437cd0118fe6",
    "shop26c2p5_s3+ov2": "33d6bbd7f671dda8c893c586acfc9da0e2feeb38c6cdd65936136a2f2f3a2215",
}
SLOT1 = ("shop26c2p1_s1+ov2", "shop26c2p1_s2+ov2", "shop26c2p1_s3+ov2")
KIND_AGENTS = {"a": SLOT1, "b1": tuple(MODEL_PINS), "b2": tuple(MODEL_PINS)}

#: prereg section 8 (Q11): the stable host ids; the host name is recorded, never compared
HOST_PINS = {"mac": "0C954A82-D967-5DA6-9D85-A6A71A8941BC", "linux": "ac75ff33f4294166a162f854b16a56d8"}

SPENT = range(939000, 940000)                         # C2-O's spent block: the evidence runs' only deals
FIXTURE = range(989000, 989100)                       # the fixture smoke's block (never evidence)
KIND_LISTS = {"b1": list(SPENT), "b2": list(range(939000, 939500))}
ALLOCATION_SHA256 = "2470e6fe4ddd0a4cf9fdbdb670fb0138e7bb330a12a85e72dfd03169df59e809"   # facts 7
N_FIT, N_ALLOC = 200, 300
CHUNK_GAMES = 25
ROUND33_FILES = ("round33_shadow.py", "round33_step1.py", "round33_run.py", "round33_watchdog.py", "round33_i0.py")
#: the manifest's fields and their JSON types (check_types): a type; (str, None) str or null; (list, str) and (dict, str)
#: a list of str and a dict of str values; a dict, a nested object with these typed fields
MANIFEST_TYPES = {"tool": str, "kind": str, "arm": str, "arms": (list, str), "agents": (list, str), "models": (dict, str),
                  "deals": {"lists": dict, "list_sha256": str}, "allocation_sha256": (str, None), "code": (dict, str),
                  "git": str, "trees": (dict, str), "host": {"id": str, "name": str}, "workers": int, "chunk_games": int,
                  "caps": {"time_seconds": int, "disk_bytes": int}, "i0_report_sha256": (str, None),
                  "i0_mac_report_sha256": (str, None),
                  "i0_ckpt_set_sha256": (dict, str), "i0_done_sha256": (dict, str)}
MANIFEST_KEYS = tuple(MANIFEST_TYPES)

#: the I0 report (round33_i0.py; build_design.md Interface v2 D) top-level fields admission reads (None: any type)
I0_TOOL = "round33 i0"
I0_TYPES = {"tool": str, "git_head": str, "code_pins": (dict, str), "host": {"id": str, "name": str}, "machine": None,
            "workers": int, "engine": dict, "deps": (dict, str), "i0_list_sha256": str, "tree_clean": bool,
            "optimize": int, "arms": dict, "pass": bool}
#: the committed frozen I0 list (its sha256 is round33_step1.I0_SHA256): 24 base rows, then the extension in order
I0_LIST = ROOT / "notes" / "decisions" / "rust_port" / "round33" / "i0_list.tsv"
I0_BASE = 24
#: Interface v2 E: the I0 checks every evidence run needs ({arm: check names}); b2 adds RR78AO1C's own
BLOCKING_CHECKS = {"AO1C": ("i", "passes_agree"), "SHAO1C": ("ii", "passes_agree"),
                   "RAO1C": ("iii", "iv", "passes_agree")}
KIND_CHECKS = {"a": BLOCKING_CHECKS, "b1": BLOCKING_CHECKS,
               "b2": {**BLOCKING_CHECKS, "RR78AO1C": ("iii", "iv", "passes_agree")}}
MAC_TIME_CAP = {"a": 1800, "b1": 9000, "b2": 5400}       # prereg 7: 0.5, 2.5 and 1.5 active Mac hours
A_DISK_CAP = 500_000_000                                # prereg 7: (a)'s fixed 0.5 GB (GB = 10^9 bytes)
DISK_MARGIN = Fraction(5, 4)                            # prereg 7: (b1), (b2) disk cap = 1.25 x bytes per game x games
#: prereg 7, Q5: the pinned Mac reference in games/s, used only with no Mac I0 report; (a) only (b1 and b2 never fit it)
PINNED_MAC_RATE = {"a": Fraction(11, 7)}
TYPE_NAMES = {str: "str", int: "int", list: "list", dict: "dict", bool: "bool", None: "null"}
REGISTRY = "round33_launches.tsv"                       # beside OUT: one launch per evidence kind (fix4 property 1)
REGISTRY_COLUMNS = ("kind", "out", "manifest_sha256", "utc")


# ------------------------------------------------------------------------------------------------ the frozen inputs
def allocation_text() -> str:
    """Run (a)'s allocation text (prereg 3(a), facts 7), from round33_step1."""
    import round33_step1
    return round33_step1.allocation_text(round33_step1.allocation())


def allocation() -> tuple[str, list[int]]:
    """(sha256 of the allocation text, its deals in rank order)."""
    text = allocation_text()
    return hashlib.sha256(text.encode()).hexdigest(), [int(r.split("\t")[1]) for r in text.splitlines()[1:]]


def code_pins() -> dict[str, str]:
    """sha256 of every file a Stage C game runs (shop26_stage_c.CODE_FILES) plus the Round 33 files present."""
    import shop26_stage_c as sc
    here = ROOT / "scripts"
    return {**sc.code_pins(), **{f: hashlib.sha256((here / f).read_bytes()).hexdigest()
                                 for f in ROUND33_FILES if (here / f).exists()}}


def git_head() -> str:
    g = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    if g.returncode != 0:
        raise SystemExit(f"round33: git rev-parse failed: {g.stderr.strip()}")
    return g.stdout.strip()


GIT_TREES = ("scripts", "native", "tests")


def git_trees(rev: str = "HEAD") -> dict[str, str]:
    """The git tree ids of scripts/, native/ and tests/ at commit `rev`: what binds an I0 report and a manifest to this
    checkout (A1.1: a head whose scripts/, native/ and tests/ equal it). SystemExit when `rev` is not in this
    repository."""
    g = subprocess.run(["git", "-C", str(ROOT), "rev-parse", *(f"{rev}:{d}" for d in GIT_TREES)], capture_output=True,
                       text=True)
    if g.returncode != 0 or len(got := g.stdout.split()) != len(GIT_TREES):
        raise SystemExit(f"round33: git rev-parse {rev}:{{{','.join(GIT_TREES)}}} failed ({g.stderr.strip()}); fetch "
                         f"that commit")
    return dict(zip(GIT_TREES, got))


def tree_clean(root: Path = ROOT, files: list[str] | tuple = ()) -> bool:
    """No tracked file under `root` differs from HEAD (`git status --porcelain --untracked-files=no` is empty) and every
    path in `files` is tracked, so working-tree hashes of those files are the commit's."""
    st = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"], capture_output=True,
                        text=True)
    ls = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *files], capture_output=True,
                        text=True)
    return st.returncode == 0 and st.stdout.strip() == "" and ls.returncode == 0


def refuse_optimized(where: str) -> None:
    """Python run with -O or PYTHONOPTIMIZE strips the assert statements that carry the isolation, mask and execution
    checks (Sol r2 finding 3): refused."""
    if sys.flags.optimize != 0 or not __debug__:
        raise SystemExit(f"round33: {where} runs optimized Python (sys.flags.optimize {sys.flags.optimize}); its "
                         f"assertions would not run; refused")


def host_id() -> str:
    """The Mac's IOPlatformUUID or Linux's /etc/machine-id."""
    if sys.platform == "darwin":
        out = subprocess.run(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"], capture_output=True, text=True).stdout
        for line in out.splitlines():
            if '"IOPlatformUUID"' in line:
                return line.split("=", 1)[1].strip().strip('"')
        raise SystemExit("round33: no IOPlatformUUID in ioreg's output")
    return Path("/etc/machine-id").read_text().strip()


def host() -> dict[str, str]:
    """The host dict a manifest and an I0 report record: the stable id (compared) and the name (never compared)."""
    return {"id": host_id(), "name": platform.node()}


def runtime_env() -> dict:
    """This runtime's engine and dependency identity, as rust_shop_panel.identity records them in `identity.engine` and
    `identity.s26c.deps` (shop26_stage_c.environment's shape)."""
    import shop26_stage_b as s26
    from balatro_wrappers import engine_provenance
    eng = engine_provenance()
    return {"engine": {k: eng[k] for k in ("version", "wheel", "wheel_sha256")}, "deps": s26.dep_versions()}


def model_sha(agent: str) -> str:
    """sha256 of the agent's model file on disk (its greedy row in reevaluate.ROWS)."""
    from rust_shop_panel import agent_row
    return hashlib.sha256((ROOT / agent_row(agent)[0]).read_bytes()).hexdigest()


def list_sha(lists: dict[str, list[int]]) -> str:
    """rust_shop_panel.deal_list_sha: the hash finalize_panel.list_pairs checks."""
    return hashlib.sha256(json.dumps(lists, sort_keys=True).encode()).hexdigest()


def manifest_sha(out: Path) -> str:
    return hashlib.sha256((Path(out) / "manifest.json").read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ admission
def check_types(doc: dict, schema: dict, what: str, prefix: str = "") -> None:
    """Each field of `doc` present in `schema` has its JSON type (MANIFEST_TYPES's forms; bool is never int). SystemExit
    naming the field and the type it needs."""
    for k, t in schema.items():
        if k not in doc:
            continue
        v, name = doc[k], prefix + k
        if t is None:                                    # present, any type
            continue
        if isinstance(t, dict):
            ok, want = type(v) is dict, "dict"
        elif isinstance(t, tuple) and t[1] is None:
            ok, want = v is None or type(v) is t[0], f"{TYPE_NAMES[t[0]]} or null"
        elif isinstance(t, tuple):
            ok = type(v) is t[0] and all(type(x) is t[1] for x in (v.values() if t[0] is dict else v))
            want = f"{TYPE_NAMES[t[0]]} of {TYPE_NAMES[t[1]]}"
        else:
            ok, want = type(v) is t, TYPE_NAMES[t]
        if not ok:
            raise SystemExit(f"round33: {what} field {name!r} must be {want}, not {type(v).__name__} ({str(v)[:60]})")
        if isinstance(t, dict):
            check_types(v, t, what, f"{name}.")


def check_lists(kind: str, agents: list[str], lists: dict) -> None:
    """Each agent's ordered deal list against its kind's rule (prereg 3; build design "Driver and watchdog")."""
    if not isinstance(lists, dict) or sorted(lists) != sorted(agents):          # (the pin sorts the keys)
        raise SystemExit(f"round33: the deal lists {list(lists) if isinstance(lists, dict) else lists} are not the "
                         f"agents {agents}")
    if kind == "a":
        want = allocation()[1]
    elif kind in KIND_LISTS:
        want = KIND_LISTS[kind]
    for a, deals in lists.items():
        if not isinstance(deals, list) or not deals or not all(type(d) is int for d in deals) \
                or len(set(deals)) != len(deals):
            raise SystemExit(f"round33: {a}'s deal list is empty, not integers, or has a deal twice")
        if kind in EVIDENCE_KINDS and deals != want:
            raise SystemExit(f"round33: run ({kind}) plays its frozen list in order; {a}'s list differs")
        if kind == "fixture" and (bad := [d for d in deals if d not in FIXTURE]):
            raise SystemExit(f"round33: the fixture plays 989000-989099 only; {a} lists {bad[:5]}")
        if kind == "I0" and (bad := [d for d in deals if d not in allocation()[1][:N_FIT]]):
            raise SystemExit(f"round33: I0 plays (a)'s fit deals only; {a} lists {bad[:5]}")


def load_i0(path: str | Path, what: str) -> tuple[str, dict]:
    """(sha256 of the report's bytes, the report) with every number read as an exact decimal (Fraction); NaN and the
    infinities are refused, and so is a missing or mistyped field."""
    def no_constant(c):
        raise SystemExit(f"round33: the {what} {path} holds {c}")
    try:
        raw = Path(path).read_bytes()
        rep = json.loads(raw, parse_float=Fraction, parse_constant=no_constant)
    except (OSError, ValueError) as e:
        raise SystemExit(f"round33: the {what} {path} is unreadable: {e}")
    if not isinstance(rep, dict) or (missing := sorted(set(I0_TYPES) - set(rep))):
        raise SystemExit(f"round33: the {what} {path} lacks {missing if isinstance(rep, dict) else list(I0_TYPES)}")
    check_types(rep, I0_TYPES, what)
    if "id" not in rep["host"]:
        raise SystemExit(f"round33: the {what} {path} has no host id")
    return hashlib.sha256(raw).hexdigest(), rep


class Price(NamedTuple):
    """One host's I0 price of an arm (Interface v2 D): at `workers` W, mean end-to-end worker-s per game and bytes per
    game over the `games` priced games, and the driver's final-write seconds for that priced output."""
    workers: int
    worker_s: Fraction
    bytes_per_game: Fraction
    finish_seconds: Fraction
    games: int


def i0_roster(lists: dict[str, list[int]]) -> tuple[str, int]:
    """(roster_sha256, n) of a priced output's deal lists: the first n rows of the committed frozen I0 list (the 24
    base rows, then an extension prefix), as `round33_step1.i0_text` writes them, grouped by agent in list order as
    round33_i0 hands them to the driver. SystemExit unless the file hashes to I0_SHA256 and some n in 24..60 gives
    exactly `lists`."""
    import round33_step1 as s1
    raw = I0_LIST.read_bytes()
    if hashlib.sha256(raw).hexdigest() != s1.I0_SHA256:
        raise SystemExit(f"round33: {I0_LIST} does not hash to the frozen I0 list {s1.I0_SHA256}")
    lines = raw.decode().splitlines(keepends=True)
    want: dict[str, list[int]] = {}
    for n, line in enumerate(lines[1:], 1):
        _, agent, deal, _ = line.rstrip("\n").split("\t")
        want.setdefault(agent, []).append(int(deal))
        if n >= I0_BASE and want == lists:
            return hashlib.sha256("".join(lines[:1 + n]).encode()).hexdigest(), n
    raise SystemExit(f"round33: the priced output's games {sum(len(v) for v in lists.values())} are not the frozen I0 "
                     f"list's 24 base rows plus an extension prefix")


#: the row field each rule arm's I0 coverage counts (prereg 4 I0: executed R trades, RR rerolls)
COVERAGE_FIELD = {"RAO1C": "rao_swaps", "RR78AO1C": "rr_rerolls"}
COVERAGE_MIN = 2


def i0_measure(out: Path) -> dict:
    """An I0 priced output's measurements, from its certified records (`certify`, then the checkpoint lines it bound):
    its manifest and deal lists, games (every one played in this output), worker-s per game (done.json's
    worker_seconds / games, which must be at least the games' own in-game seconds), bytes per game ((checkpoint +
    results bytes) / games, from the certified bytes, one decimal), the final-write seconds (done.json's alone), the
    results and checkpoint-set sha256, the one engine and dependency set the games recorded, and for a rule arm its
    coverage count (COVERAGE_FIELD summed over the games). round33_i0's report takes its price from here and admission re-derives it
    from here (Sol r3 finding 3)."""
    import gzip

    import round33_step1 as s1
    out = Path(out)
    done, done_sha256 = _certify(out)
    man = json.loads((out / "manifest.json").read_text())
    games = {(a, d): g for a, d, g in s1.iter_certified(out, done["ckpt_sha256"])}
    lists = man["deals"]["lists"]
    if man["kind"] != "I0" or sorted(games) != sorted((a, d) for a, v in lists.items() for d in v) \
            or done["played"] != done["games"] or done["games"] != len(games):
        raise SystemExit(f"round33: {out} is not a whole I0 priced output (kind {man['kind']}, {len(games)} certified "
                         f"games, done.json {done['played']} of {done['games']} played)")
    in_game = sum(float(g["seconds"]) for g in games.values())
    per_game = worker_time(done["worker_seconds"], len(games))[1]       # the driver's own rounding
    if not done["worker_seconds"] >= in_game or done["worker_s_per_game"] != per_game:
        raise SystemExit(f"round33: {out}: done.json's worker_s_per_game {done['worker_s_per_game']} is not its "
                         f"worker_seconds {done['worker_seconds']} / {len(games)} games, or those are less than the games' "
                         f"own {in_game:.3f} s")
    idents = {json.dumps([g["identity"]["engine"], g["identity"]["s26c"]["deps"]], sort_keys=True)
              for g in games.values()}
    if len(idents) != 1:
        raise SystemExit(f"round33: {out}: its games ran {len(idents)} engine and dependency sets")
    engine, deps = json.loads(idents.pop())
    ckpt = sum(len(s1.read_bytes(p)) for p in (out / "ckpt").iterdir())
    res = out / "results.json"
    results = res.stat().st_size if res.exists() else len(gzip.decompress((out / "results.json.gz").read_bytes()))
    field = COVERAGE_FIELD.get(man["arm"])
    return {"manifest": man, "lists": lists, "games": len(games), "worker_s_per_game": done["worker_s_per_game"],
            "bytes_per_game": round((ckpt + results) / len(games), 1), "finish_seconds": done["finish_seconds"],
            "results_sha256": done["results_sha256"], "ckpt_set_sha256": done["ckpt_set_sha256"],
            "done_sha256": done_sha256, "engine": engine,
            "deps": deps, "coverage": None if field is None else sum(int(g["row"][field]) for g in games.values())}


def same(report, derived) -> bool:
    """A report field (numbers read as exact decimals) equals a derived value (JSON floats compared as their decimal)."""
    if type(derived) is float:
        return type(report) in (int, Fraction) and Fraction(report) == Fraction(repr(derived))
    return type(report) is type(derived) and report == derived


class PricedHashes(NamedTuple):
    ckpt_set_sha256: str
    done_sha256: str


def i0_derived(rep: dict, arm: str, what: str, folder: Path, trees: dict[str, str]) -> PricedHashes:
    """The checkpoint and receipt hashes of the priced output if it matches the report and frozen roster."""
    got = i0_measure(folder / arm)
    man, x = got["manifest"], rep["arms"][arm]
    if (man["arm"], man["workers"], man.get("trees"), man["code"], man["host"]["id"], got["engine"], got["deps"]) != \
            (arm, rep["workers"], trees, rep["code_pins"], rep["host"]["id"], rep["engine"], rep["deps"]):
        raise SystemExit(f"round33: the {what}'s {arm} priced output {folder / arm} is not that arm's at the report's W, "
                         f"git trees, code pins, host, engine and deps")
    roster, n = i0_roster(got["lists"])
    derived = {"roster_sha256": roster, "priced_games": n, "games": n, "price_worker_s": got["worker_s_per_game"],
               "bytes_per_game": got["bytes_per_game"], "finish_seconds": got["finish_seconds"],
               "results_sha256": got["results_sha256"], "done_sha256": got["done_sha256"]}
    if got["coverage"] is not None:
        derived["coverage_pass"] = got["coverage"] >= COVERAGE_MIN
        if not isinstance(x.get("coverage"), dict) or not same(x["coverage"].get("count"), got["coverage"]):
            raise SystemExit(f"round33: the {what}'s {arm} coverage {x.get('coverage')} is not its certified priced "
                             f"output's {got['coverage']} ({COVERAGE_FIELD[arm]})")
    for k, v in derived.items():
        if not same(x.get(k), v):
            raise SystemExit(f"round33: the {what}'s {arm} {k} {x.get(k)!r} is not its certified priced output's {v!r} "
                             f"({folder / arm})")
    return PricedHashes(got["ckpt_set_sha256"], got["done_sha256"])


def i0_price(rep: dict, kind: str, what: str, folder: Path) -> tuple[Price, dict[str, PricedHashes]]:
    """Run `kind`'s arm price and the hashes of each priced output used to admit it. SystemExit on a mismatch.
    The report is an index (Sol r3 finding 3): each required check verdict, and the
    run arm's coverage, must equal what `round33_i0.recheck` recomputes from the I0 records in the report's own folder
    (r4 fix), and every number is its arms' priced outputs' there, `folder/<arm>` (round33_i0's layout), each certified
    and re-derived (i0_derived) for every arm KIND_CHECKS names."""
    import round33_step1 as s1
    arm = KIND_ARMS[kind][0]
    if rep["tool"] != I0_TOOL:
        raise SystemExit(f"round33: the {what}'s tool is {rep['tool']!r}, not {I0_TOOL!r}")
    if rep["pass"] is not True:
        raise SystemExit(f"round33: the {what} does not pass")
    if rep["optimize"] != 0:
        raise SystemExit(f"round33: the {what} ran optimized Python (optimize {rep['optimize']}); its checks did not run")
    if rep["tree_clean"] is not True:
        raise SystemExit(f"round33: the {what} was not made from a clean tree (tree_clean {rep['tree_clean']})")
    if rep["i0_list_sha256"] != s1.I0_SHA256:
        raise SystemExit(f"round33: the {what}'s i0_list_sha256 {rep['i0_list_sha256']} is not the frozen I0 list's "
                         f"{s1.I0_SHA256}")
    trees = git_trees(rep["git_head"])
    if trees != git_trees():
        raise SystemExit(f"round33: the {what}'s commit {rep['git_head']} has other scripts/, native/ or tests/ git "
                         f"trees than this checkout's {git_head()}")
    pins = code_pins()
    if rep["code_pins"] != pins:
        diff = sorted(k for k in set(pins) | set(rep["code_pins"]) if pins.get(k) != rep["code_pins"].get(k))
        raise SystemExit(f"round33: the {what}'s code pins differ from this run's for {diff}")
    if rep["workers"] < 1:
        raise SystemExit(f"round33: the {what}'s worker count must be a positive integer ({rep['workers']!r})")
    x = rep["arms"].get(arm)
    if not isinstance(x, dict) or x.get("pass") is not True:
        raise SystemExit(f"round33: the {what} has no passing {arm} (arms {sorted(rep['arms'])})")
    if x.get("error") is not None:
        raise SystemExit(f"round33: the {what}'s {arm} records an error: {x['error']!r}")
    num = {}
    for k, low in (("price_worker_s", 0), ("bytes_per_game", 0), ("finish_seconds", None)):
        v = x.get(k)
        if type(v) not in (int, Fraction) or (v <= 0 if low == 0 else v < 0):
            raise SystemExit(f"round33: the {what}'s {arm} {k} must be a {'positive' if low == 0 else 'non-negative'} "
                             f"number, not {v!r}")
        num[k] = Fraction(v)
    if kind != "a" and x.get("coverage_pass") is not True:
        raise SystemExit(f"round33: the {what}'s {arm} coverage did not pass (coverage_pass {x.get('coverage_pass')!r})")
    import round33_i0                                    # r4 fix: the verdicts are recomputed from the I0 records
    again = round33_i0.recheck(Path(folder), tuple(KIND_CHECKS[kind]), report=rep)
    for a, names in KIND_CHECKS[kind].items():
        checks = rep["arms"][a].get("checks") if isinstance(rep["arms"].get(a), dict) else None
        for c in names:
            got = checks.get(c) if isinstance(checks, dict) else None
            if not isinstance(got, dict) or got.get("pass") is not True or got != again[a].get(c):
                raise SystemExit(f"round33: the {what}'s {a} check {c} {got!r} is not passing as its I0 records "
                                 f"recompute it ({again[a].get(c)!r}); run ({kind}) needs it")
    if kind != "a" and (again[arm]["coverage"].get("pass") is not True or again[arm]["coverage"] != x.get("coverage")):
        raise SystemExit(f"round33: the {what}'s {arm} coverage {x.get('coverage')!r} is not passing as its I0 records "
                         f"recompute it ({again[arm]['coverage']!r})")
    hashes = {a: i0_derived(rep, a, what, Path(folder), trees) for a in KIND_CHECKS[kind]}
    return Price(rep["workers"], num["price_worker_s"], num["bytes_per_game"], num["finish_seconds"],
                 x["priced_games"]), hashes


def fit_seconds(games: int, p: Price) -> Fraction:
    """Seconds an arm of `games` games needs at an I0 price: games x worker-s / W, plus the final write, games x finish
    seconds / priced games (Interface v2 F; amendment A1 "Linux eligibility")."""
    return games * p.worker_s / p.workers + games * p.finish_seconds / p.games


def i0_envelope(kind: str, arm: str, workers: int, games: int, i0: dict | None) -> dict:
    """The evidence run's caps and I0 hashes from its local report and any Mac report.
    The priced-output hash maps use "mac/<arm>" for outputs from the second report."""
    i0 = i0 or {}
    if not i0.get("report"):
        raise SystemExit(f"round33: run ({kind}) needs its launch host's I0 report (--i0-report); its caps are derived "
                         f"from it")
    sha, rep = load_i0(i0["report"], "I0 report")
    here, hashes = i0_price(rep, kind, "I0 report", Path(i0["report"]).parent)
    if rep["host"]["id"] != host_id():
        raise SystemExit(f"round33: the I0 report's host {rep['host']['id']} is not this host {host_id()}")
    env = runtime_env()
    for k in ("engine", "deps"):
        if json.loads(json.dumps(env[k])) != rep[k]:
            raise SystemExit(f"round33: this runtime's {k} {env[k]} is not the I0 report's {rep[k]}")
    if rep["workers"] != workers:
        raise SystemExit(f"round33: W={workers} is not the I0 report's worker count {rep['workers']} (its price holds "
                         f"at that count only)")
    mac_cap, mac_sha, mac = MAC_TIME_CAP[kind], None, here
    if host_id() == HOST_PINS["mac"]:
        if i0.get("mac_report"):
            raise SystemExit("round33: a Mac launch binds its own I0 report only (no --mac-i0-report)")
        time_cap = mac_cap
    else:
        if i0.get("mac_report"):
            mac_sha, rep_mac = load_i0(i0["mac_report"], "Mac I0 report")
            if rep_mac["host"]["id"] != HOST_PINS["mac"]:
                raise SystemExit(f"round33: the Mac I0 report's host {rep_mac['host']['id']} is not the Mac "
                                 f"{HOST_PINS['mac']}")
            mac, mac_hashes = i0_price(rep_mac, kind, "Mac I0 report", Path(i0["mac_report"]).parent)
            hashes.update({f"mac/{a}": v for a, v in mac_hashes.items()})
            mac_rate, mac_need = Fraction(mac.workers) / mac.worker_s, fit_seconds(games, mac)
        elif kind in PINNED_MAC_RATE:
            mac_rate = PINNED_MAC_RATE[kind]
            mac_need = games / mac_rate
        else:
            raise SystemExit(f"round33: a Linux launch of ({kind}) needs the Mac I0 report (--mac-i0-report); the "
                             f"pinned reference route is (a)'s only (prereg 7)")
        if mac_need > mac_cap:
            raise SystemExit(f"round33: ({kind}) does not fit: on the Mac it needs {float(mac_need):.2f} s, final write "
                             f"included, > its cap {mac_cap} s (Linux never runs an arm the Mac could not finish)")
        time_cap = math.floor(mac_cap * mac_rate * here.worker_s / workers)     # Mac cap x Mac rate / Linux rate
    need = fit_seconds(games, here)
    if need > time_cap:
        raise SystemExit(f"round33: ({kind}) does not fit: {games} games x {float(here.worker_s)} worker-s / {workers} "
                         f"workers + the final write {games} x {float(here.finish_seconds)} s / {here.games} priced "
                         f"games = {float(need):.1f} s > the time cap {time_cap} s")
    disk = A_DISK_CAP if kind == "a" else math.floor(DISK_MARGIN * mac.bytes_per_game * games)
    if here.bytes_per_game * games > disk:
        raise SystemExit(f"round33: ({kind}) does not fit its disk cap: {games} games x "
                         f"{float(here.bytes_per_game)} bytes > {disk}")
    return {"caps": {"time_seconds": int(time_cap), "disk_bytes": int(disk)}, "i0_report_sha256": sha,
            "i0_mac_report_sha256": mac_sha,
            "i0_ckpt_set_sha256": {a: h.ckpt_set_sha256 for a, h in hashes.items()},
            "i0_done_sha256": {a: h.done_sha256 for a, h in hashes.items()}}


def check_manifest(doc: dict, i0: dict | None = None) -> None:
    """Every refusal of a Round 33 run, against the manifest, this checkout, model files, host and runtime, and for an
    evidence run its I0 report(s) at the paths `i0` names (i0_envelope). SystemExit on the first mismatch; no game,
    engine or pool is touched."""
    refuse_optimized("admission")
    if not isinstance(doc, dict) or sorted(doc) != sorted(MANIFEST_KEYS):
        raise SystemExit(f"round33: the manifest needs exactly {MANIFEST_KEYS} with tool {TOOL!r}")
    check_types(doc, MANIFEST_TYPES, "manifest")
    if doc["tool"] != TOOL:
        raise SystemExit(f"round33: the manifest needs exactly {MANIFEST_KEYS} with tool {TOOL!r}")
    kind, arm, agents = doc["kind"], doc["arm"], doc["agents"]
    if kind not in KIND_ARMS:
        raise SystemExit(f"round33: kind {kind!r} is not one of {sorted(KIND_ARMS)}")
    if arm not in KIND_ARMS[kind] or doc["arms"] != [arm]:
        raise SystemExit(f"round33: run {kind} plays arm {KIND_ARMS[kind]}, not {arm!r} (arms {doc['arms']})")
    import rust_scripted_shop as rss
    if arm not in rss.ARMS:
        raise SystemExit(f"round33: arm {arm} is not in rust_scripted_shop.ARMS at this code")
    if not isinstance(agents, list) or not agents or len(set(agents)) != len(agents) \
            or (bad := [a for a in agents if a not in MODEL_PINS]):
        raise SystemExit(f"round33: agents must be distinct pinned P copies; {agents}")
    if kind in KIND_AGENTS and agents != list(KIND_AGENTS[kind]):
        raise SystemExit(f"round33: run ({kind}) plays copies {list(KIND_AGENTS[kind])}, in order; not {agents}")
    if doc["models"] != {a: MODEL_PINS[a] for a in agents}:
        raise SystemExit("round33: the manifest's model sha256s are not the pinned ones (facts 2.3)")
    if bad := [a for a in agents if model_sha(a) != MODEL_PINS[a]]:
        raise SystemExit(f"round33: model files on disk differ from the pins for {bad}")
    deals = doc["deals"]
    if not isinstance(deals, dict) or sorted(deals) != ["list_sha256", "lists"]:
        raise SystemExit("round33: deals needs exactly lists and list_sha256")
    check_lists(kind, agents, deals["lists"])
    if deals["list_sha256"] != list_sha(deals["lists"]):
        raise SystemExit("round33: the deal lists do not hash to the manifest's list_sha256")
    if kind == "a":
        if doc["allocation_sha256"] != ALLOCATION_SHA256 or allocation()[0] != ALLOCATION_SHA256:
            raise SystemExit(f"round33: run (a)'s allocation must hash to {ALLOCATION_SHA256} (manifest "
                             f"{doc['allocation_sha256']}, recomputed {allocation()[0]})")
    elif doc["allocation_sha256"] is not None:
        raise SystemExit(f"round33: only run (a) binds the allocation hash (kind {kind})")
    pins = code_pins()
    if doc["code"] != pins:
        diff = sorted(k for k in set(pins) | set(doc["code"]) if pins.get(k) != doc["code"].get(k))
        raise SystemExit(f"round33: code sha256 differs from the manifest for {diff}")
    if doc["trees"] != git_trees():
        raise SystemExit(f"round33: this checkout's scripts/, native/ and tests/ git trees {git_trees()} are not the "
                         f"manifest's {doc['trees']} (commit {doc['git']})")
    host = doc["host"]
    if not isinstance(host, dict) or sorted(host) != ["id", "name"] or host["id"] not in HOST_PINS.values():
        raise SystemExit(f"round33: host {host} is not one of the pinned hosts {HOST_PINS}")
    if host["id"] != host_id():
        raise SystemExit(f"round33: this host's id {host_id()} is not the manifest's {host['id']}")
    for k in ("workers", "chunk_games"):
        if type(doc[k]) is not int or doc[k] < 1:
            raise SystemExit(f"round33: {k} must be a positive integer ({doc[k]!r})")
    n_games = sum(len(v) for v in deals["lists"].values())
    n_chunks = sum(-(-len(v) // doc["chunk_games"]) for v in deals["lists"].values())     # chunks()'s count
    if doc["workers"] > n_games or n_chunks < doc["workers"]:
        raise SystemExit(f"round33: W={doc['workers']} workers for {n_games} games in {n_chunks} chunks (chunk_games "
                         f"{doc['chunk_games']}); every worker needs a chunk (W <= games, chunks >= W)")
    caps = doc["caps"]
    if not isinstance(caps, dict) or sorted(caps) != ["disk_bytes", "time_seconds"] \
            or not all(type(v) is int and v > 0 for v in caps.values()):
        raise SystemExit(f"round33: caps needs positive integer time_seconds and disk_bytes ({caps})")
    if kind not in EVIDENCE_KINDS:
        if doc["i0_report_sha256"] is not None or doc["i0_mac_report_sha256"] is not None \
                or doc["i0_ckpt_set_sha256"] or doc["i0_done_sha256"]:
            raise SystemExit(f"round33: a {kind} run binds no I0 report")
        return
    if not tree_clean(ROOT, [f"scripts/{f}" for f in sorted(doc["code"])]):
        raise SystemExit(f"round33: run ({kind}) launches from a clean tree only (a tracked file differs from HEAD "
                         f"{doc['git']}, or a pinned code file is untracked); commit first")
    games = sum(len(v) for v in deals["lists"].values())
    want = i0_envelope(kind, arm, doc["workers"], games, i0)
    for k in ("i0_report_sha256", "i0_mac_report_sha256", "i0_ckpt_set_sha256", "i0_done_sha256"):
        if doc[k] != want[k]:
            raise SystemExit(f"round33: the manifest's {k} {doc[k]} is not the given report's {want[k]}")
    if caps != want["caps"]:
        raise SystemExit(f"round33: the manifest's caps {caps} are not the ones derived from prereg 7 and I0 "
                         f"{want['caps']}")


def build_manifest(kind: str, arm: str, workers: int, time_cap: int | None = None, disk_cap: int | None = None,
                   lists: dict[str, list[int]] | None = None, chunk_games: int = CHUNK_GAMES,
                   i0: dict | None = None) -> dict:
    """The manifest of one run: (a), (b1), (b2) from their frozen rules (no `lists`) with caps derived from the I0
    report(s) `i0` names (no caps given); `fixture` and `I0` from `lists` and the given caps."""
    refuse_optimized("admission")
    bound = {"i0_report_sha256": None, "i0_mac_report_sha256": None, "i0_ckpt_set_sha256": {}, "i0_done_sha256": {}}
    if kind in EVIDENCE_KINDS:
        if lists is not None:
            raise SystemExit(f"round33: run ({kind}) takes its copies and deals from the frozen rules, not a list")
        if time_cap is not None or disk_cap is not None:
            raise SystemExit(f"round33: run ({kind})'s caps are derived from prereg 7 and its I0 report, never given")
        want = allocation()[1] if kind == "a" else KIND_LISTS[kind]
        lists = {a: list(want) for a in KIND_AGENTS[kind]}
        bound = i0_envelope(kind, arm, workers, sum(len(v) for v in lists.values()), i0)
        time_cap, disk_cap = bound["caps"]["time_seconds"], bound["caps"]["disk_bytes"]
    elif not lists:
        raise SystemExit(f"round33: a {kind} run needs a deal list")
    agents = list(lists)
    return {**bound, "tool": TOOL, "kind": kind, "arm": arm, "arms": [arm], "agents": agents,
            "models": {a: MODEL_PINS.get(a, "") for a in agents},
            "deals": {"lists": lists, "list_sha256": list_sha(lists)},
            "allocation_sha256": allocation()[0] if kind == "a" else None, "code": code_pins(), "git": git_head(),
            "trees": git_trees(),
            "host": host(), "workers": workers, "chunk_games": chunk_games,
            "caps": {"time_seconds": time_cap, "disk_bytes": disk_cap}}


def launches(out: Path, registry: str = REGISTRY) -> list[dict]:
    """The rows of the launch registry beside OUT ([] when there is none); SystemExit when it is unreadable. `registry`:
    the file name (Round 34 keeps its own, round34_run.REGISTRY)."""
    p = Path(out).resolve().parent / registry
    if not p.exists():
        return []
    lines = [line.split("\t") for line in p.read_text().splitlines()]
    if not lines or lines[0] != list(REGISTRY_COLUMNS) or any(len(x) != len(REGISTRY_COLUMNS) for x in lines):
        raise SystemExit(f"round33: {p} is not a launch registry with columns {REGISTRY_COLUMNS}")
    return [dict(zip(REGISTRY_COLUMNS, x)) for x in lines[1:]]


def register(out: Path, kind: str, msha: str, launch: bool = False, registry: str = REGISTRY) -> None:
    """Admission of evidence run `kind` on OUT with manifest `msha`: refused when the registry beside OUT lists `kind`
    under another OUT basename or manifest; at a watched launch (`launch`), (kind, OUT basename, manifest sha256, UTC
    time) is appended once."""
    import fcntl
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out.parent / (registry + ".lock"), "a") as lock:   # the read and the append under one lock: two
        fcntl.flock(lock, fcntl.LOCK_EX)                           # launches at once admit exactly one
        mine = [r for r in launches(out, registry) if r["kind"] == kind]
        if other := [r for r in mine if (r["out"], r["manifest_sha256"]) != (out.name, msha)]:
            raise SystemExit(f"round33: run ({kind}) was launched already as {other[0]['out']} (manifest "
                             f"{other[0]['manifest_sha256']}, {out.parent / registry}); one launch per evidence kind")
        if launch and not mine:
            p = out.parent / registry
            with open(p, "a") as f:
                if f.tell() == 0:
                    f.write("\t".join(REGISTRY_COLUMNS) + "\n")
                f.write(f"{kind}\t{out.name}\t{msha}\t{wd.utc(time.time())}\n")
                f.flush()
                os.fsync(f.fileno())


def write_manifest(out: Path, doc: dict, i0: dict | None = None) -> str:
    """Admit `doc`, then pin it as OUT/manifest.json (an existing pin must be the same bytes) and, for an evidence run,
    register its launch (a new pin for a kind the registry lists already is refused). Returns its sha256."""
    check_manifest(doc, i0)
    out = Path(out)
    text = json.dumps(doc, indent=1, sort_keys=True) + "\n"
    pin = out / "manifest.json"
    evidence = doc["kind"] in EVIDENCE_KINDS
    if pin.exists():
        if pin.read_text() != text:
            raise SystemExit(f"{pin}: a different manifest is pinned here; use a new --out")
    else:
        if evidence and (old := [r for r in launches(out) if r["kind"] == doc["kind"]]):
            raise SystemExit(f"round33: run ({doc['kind']}) was launched already as {old[0]['out']} "
                             f"({Path(out).resolve().parent / REGISTRY}); a launch is never repeated")
        out.mkdir(parents=True, exist_ok=True)
        tmp = out / "manifest.json.tmp"
        tmp.write_text(text)
        os.replace(tmp, pin)
    if evidence:
        register(out, doc["kind"], manifest_sha(out))
    return manifest_sha(out)


def admit(out: Path, sha256: str | None = None, i0: dict | None = None) -> dict:
    """OUT/manifest.json, admitted (check_manifest, against the I0 report(s) `i0` names), and its bytes' sha256 equal
    to `sha256` when given."""
    pin = Path(out) / "manifest.json"
    if not pin.exists():
        raise SystemExit(f"{pin}: no manifest (round33_run.py manifest writes it)")
    if sha256 is not None and manifest_sha(out) != sha256:
        raise SystemExit(f"{pin}: sha256 {manifest_sha(out)} is not the logged {sha256}")
    doc = json.loads(pin.read_text())
    check_manifest(doc, i0)
    if doc["kind"] in EVIDENCE_KINDS:
        register(out, doc["kind"], manifest_sha(out))
    return doc


# ------------------------------------------------------------------------------------------------ the run
def check_watchdog(out: Path, doc: dict) -> int | None:
    """Runs (a), (b1), (b2) start only under round33_watchdog.py with the manifest's caps on this OUT (prereg 7:
    enforcement through completion and the final write). Return the verified watchdog PID, or None unwatched."""
    env = os.environ.get(wd.ENV)
    if env is None:
        if doc["kind"] in EVIDENCE_KINDS:
            raise SystemExit(f"round33: run ({doc['kind']}) starts only under round33_watchdog.py with its caps")
        return None
    w = json.loads(env)
    want = {"out": str(Path(out).resolve()), "time_seconds": doc["caps"]["time_seconds"],
            "disk_bytes": doc["caps"]["disk_bytes"]}
    if {k: w.get(k) for k in want} != want or set(w) != {*want, "segment", "pid"} \
            or any(type(w[k]) is not int or w[k] < 1 for k in ("segment", "pid")):
        raise SystemExit(f"round33: the watchdog enforces {w}, the manifest needs {want}, a segment number and a PID")
    require_watchdog_parent(w["pid"])
    return w["pid"]


def require_watchdog_parent(pid: int | None) -> None:
    if pid is not None and os.getppid() != pid:
        raise SystemExit(f"round33: the watchdog (pid {pid}) is gone; resume under a new watchdog")


def watchdog_segment() -> int | None:
    """The watchdog segment this driver runs in (round33_watchdog's ROUND33_WATCHDOG `segment`), None unwatched."""
    env = os.environ.get(wd.ENV)
    return None if env is None else json.loads(env).get("segment")     # check_watchdog checks it


def chunks(doc: dict) -> list[tuple[tuple, str]]:
    """(run_job job, checkpoint tag) pairs: each copy's list in contiguous chunks of about `chunk_games` games, in
    list order; the same manifest always gives the same tags, so a restart resumes every chunk's checkpoint."""
    from dataclasses import asdict

    import rust_scripted_shop as rss
    from rust_shop_panel import chunk_jobs
    th = asdict(rss.THRESHOLDS)
    out = []
    for a, deals in doc["deals"]["lists"].items():
        k = -(-len(deals) // doc["chunk_games"])
        out += chunk_jobs([(a, doc["arm"], len(deals), tuple(deals), th)], k)
    return out


def ckpt_lines(path: Path) -> int:
    return sum(1 for line in open(path) if line.strip()) if path.exists() else 0


class Stopped(RuntimeError):
    """A chunk not started because another chunk of the run failed (the pool's stop flag was set)."""


_STOP = None                                              # the pool's stop flag, in each worker (pool_init)
WATCHDOG_POLL = 1.0                                       # seconds between the driver's looks at its watchdog


def pool_init(stop) -> None:
    """Each worker: plain Python only (refuse_optimized), one torch thread, and the run's shared stop flag."""
    global _STOP
    refuse_optimized("a pool worker")
    from machine import cap_torch_threads
    cap_torch_threads(1)
    _STOP = stop


def play_chunk(args: tuple) -> tuple[dict, float, int]:
    """One chunk in a worker: (run_job's result, end-to-end seconds including the model load, games played now). A
    chunk never starts once the stop flag is set, and a chunk that raises sets it before the error leaves the worker,
    so the chunk the pool already queued behind it cannot start either (Sol r1 finding 7). `check` (Round 34; Round 33
    passes None) gives the failures of the games the chunk recorded now, `check(path, job, lines before)`: any failure
    raises here, at the game boundary, so the stop flag is set before this worker can start another chunk."""

    from rust_shop_panel import run_job
    job, ckpt, tag, check = args
    if _STOP is not None and _STOP.is_set():
        raise Stopped(f"{job[0]} {tag}: not started, another chunk failed")
    path = Path(ckpt) / f"{job[0]}_{job[1]}{tag}.jsonl"
    before, t0 = ckpt_lines(path), time.perf_counter()
    try:
        res = run_job(job, ckpt, tag, False)
        if check is not None and (bad := check(path, job, before)):
            raise RuntimeError(f"a recorded game fails its checks: {bad[0]}")
    except BaseException:
        if _STOP is not None:
            _STOP.set()
        raise
    return res, time.perf_counter() - t0, ckpt_lines(path) - before


def stop_pool(pool, stop) -> None:
    """Set the stop flag, cancel every queued chunk and kill the workers (their in-flight games end now)."""
    stop.set()
    procs = list((pool._processes or {}).values())        # ProcessPoolExecutor has no public kill before 3.14
    pool.shutdown(wait=False, cancel_futures=True)
    for proc in procs:
        proc.kill()
    for proc in procs:
        proc.join(10)
    pool.shutdown(wait=True)


def play(out: Path, doc: dict, timings: list | None = None, started=None, poll=None,
         context: str | None = None, check=None) -> tuple[list[dict], float, int]:
    """Every chunk on one pool of `workers` processes; (merged results, worker-seconds, games played now). The first
    chunk that raises (identity, isolation, mask, HalfSwap, validity, execution: any exception) stops the arm (prereg
    7): no further chunk starts, the workers are killed, OUT/invalid.json records the error, and SystemExit. Under the
    watchdog, a driver whose parent (the watchdog: run the driver as its direct child) has gone stops the pool and exits
    within WATCHDOG_POLL seconds, resumable (no invalid.json), so no game plays unwatched. Round 34's hooks (all
    optional; Round 33 passes none): `timings` gets one (agent, chunk tag, end-to-end worker-seconds, games played now)
    per chunk as each chunk finishes; `started(pool)` runs once every chunk is submitted (the pool's workers exist);
    `poll()` runs at every look and returns failures (a recorded game that fails its checks), which stop the pool like
    a failed chunk (OUT/invalid.json, SystemExit); `context` is the multiprocessing start method (default the
    platform's); `check` is play_chunk's per-chunk check of the games it recorded, run in the worker (picklable)."""
    import multiprocessing as mp
    from concurrent.futures import FIRST_EXCEPTION, ProcessPoolExecutor, wait

    from rust_shop_panel import merge_chunks
    args = [(job, str(Path(out) / "ckpt"), tag, check) for job, tag in chunks(doc)]
    ctx = mp.get_context(context)
    stop = ctx.Event()
    env = os.environ.get(wd.ENV)
    parent = json.loads(env)["pid"] if env is not None else None
    require_watchdog_parent(parent)
    pool = ProcessPoolExecutor(doc["workers"], mp_context=ctx, initializer=pool_init, initargs=(stop,))
    timed, recorded = set(), []

    def collect() -> None:
        for i, f in enumerate(futures):
            if i not in timed and f.done() and not f.cancelled() and f.exception() is None:
                timed.add(i)
                (job, _, tag, _), (_, s, n) = args[i], f.result()
                timings.append((job[0], tag, s, n))
    try:
        futures = [pool.submit(play_chunk, a) for a in args]
        if started is not None:
            started(pool)
        while True:
            done, pending = wait(futures, timeout=WATCHDOG_POLL, return_when=FIRST_EXCEPTION)
            require_watchdog_parent(parent)
            if timings is not None:
                collect()
            if poll is not None and (recorded := poll()):
                break
            if not pending or any(not f.cancelled() and f.exception() for f in done):
                break
    except BaseException:
        stop_pool(pool, stop)
        raise
    if recorded:
        stop_pool(pool, stop)
        write_atomic(out, "invalid.json", json.dumps({"problems": recorded}, indent=1) + "\n")
        raise SystemExit(f"round33: a recorded game fails its checks, the run stops (prereg 7) and is unresolved: "
                         f"{recorded[0]}")
    failed = [(a, f.exception()) for a, f in zip(args, futures) if f.done() and not f.cancelled() and f.exception()]
    if failed:
        stop_pool(pool, stop)
        (job, _, tag, _), err = next(((a, e) for a, e in failed if not isinstance(e, Stopped)), failed[0])
        text, chunk = f"{type(err).__name__}: {err}", f"{job[0]} {job[1]}{tag}"
        write_atomic(out, "invalid.json", json.dumps({"error": text, "chunk": chunk}, indent=1) + "\n")
        raise SystemExit(f"round33: chunk {chunk} failed, the run stops (prereg 7) and is unresolved: {text}")
    pool.shutdown(wait=True)
    got = [f.result() for f in futures]
    if timings is not None:
        collect()
    parts = [r for r, _, _ in got]
    merged = merge_chunks(parts)
    check_merged(parts, merged)
    return merged, sum(s for _, s, _ in got), sum(n for _, _, n in got)


def check_merged(parts: list[dict], merged: list[dict]) -> None:
    """Every list a chunk returned is whole in the merge: rust_shop_panel.merge_chunks extends only its STREAMS, so a
    stream outside them would keep the first chunk's rows alone."""
    for m in merged:
        mine = [r for r in parts if (r["agent"], r["arm"]) == (m["agent"], m["arm"])]
        for k in sorted({k for r in mine for k, v in r.items() if isinstance(v, list)}):
            want = sum(len(r.get(k) or []) for r in mine)
            if len(m.get(k) or []) != want:
                raise SystemExit(f"round33: {m['agent']} {m['arm']}: merged {k} has {len(m.get(k) or [])} rows, its "
                                 f"chunks {want} (rust_shop_panel.STREAMS must name it)")


VALIDITY_KIND = {"RAO1C": "R", "RR78AO1C": "RR"}          # every other Round 33 arm: plain AO1C steps


def validity(r: dict, arm: str) -> list[str]:
    """Round 33's validity variant (round33_step1.validity) for this arm's scripted steps."""
    import round33_step1
    return round33_step1.validity(r, VALIDITY_KIND.get(arm, "plain"))


def verify(out: Path, doc: dict, data: dict) -> list[str]:
    """The finished run before results.json: finalize_panel's list check (results and checkpoints against the pinned
    lists), the pinned model in every identity, the joker reorder rule, and validity on every copy."""
    import ao_check
    import finalize_panel
    finalize_panel.list_pairs(Path(out), data)
    bad = [f"{r['agent']}: identity model {r['identity'].get('model_sha256')}" for r in data["results"]
           if r["identity"].get("model_sha256") != MODEL_PINS[r["agent"]]]
    bad += ao_check.failures(data)
    for r in data["results"]:
        bad += [f"{r['agent']} {r['arm']}: {x}" for x in validity(r, r["arm"])]
    return bad


def write_atomic(out: Path, name: str, text: str, watchdog_pid: int | None = None) -> None:
    """OUT/name through a flushed temporary file; refused once the watchdog has capped OUT, or, with `watchdog_pid`,
    when this process's parent is no longer that watchdog (looked at just before the rename)."""
    out = Path(out)
    tmp = out / f"{name}.tmp"
    with open(tmp, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    if (out / wd.CAPPED).exists():
        tmp.unlink()
        raise SystemExit(f"round33: {out / wd.CAPPED} exists; {name} is not written")
    if watchdog_pid is not None and os.getppid() != watchdog_pid:
        tmp.unlink()
        raise SystemExit(f"round33: the watchdog (pid {watchdog_pid}) is gone; {name} is not written (resume under a "
                         f"new watchdog: it finalizes the cached games)")
    os.replace(tmp, out / name)


def run(out: Path, sha256: str | None = None, i0: dict | None = None) -> dict:
    """Admit, play (resuming), verify, then write OUT/results.json and OUT/done.json (atomically, in that order;
    done.json holds the results' sha256, every checkpoint's sha256 and the set's, the validity problems, [] here, and
    ao_check "pass"). A capped OUT, or an unresolved one (OUT/invalid.json: a failed chunk or check), is refused, even
    with a done.json. Finalization survives a lost watchdog (fix4 property 4): under a watchdog, done.json is renamed
    into place only while that watchdog is still this driver's parent, so a driver that lost it exits non-zero without
    done.json and the resumed segment finds every game cached and re-runs merge, verify and the final write. A
    done.json whose segment has no exit row in the ledger (its watchdog died after the rename) is re-verified and
    republished under the new segment. The same recovery applies after a watchdog stop signal killed the producer.
    A receipt from a successful segment or a segment that failed for another reason makes run refuse."""
    from dataclasses import asdict

    import machine
    import rust_scripted_shop as rss
    out = Path(out)
    if (out / wd.CAPPED).exists():
        raise SystemExit(f"round33: {out / wd.CAPPED} exists; a capped run never starts again")
    if (out / "invalid.json").exists():
        raise SystemExit(f"round33: {out / 'invalid.json'} exists; an unresolved run never starts again")
    segment = watchdog_segment()
    if (out / "done.json").exists():
        seg = json.loads((out / "done.json").read_text()).get("segment")
        if type(segment) is not int or type(seg) is not int or seg >= segment or \
                any(r["event"] == "exit" and r["segment"] == str(seg) and r["note"] != "signal"
                    for r in wd.read_ledger(out).rows):
            raise SystemExit(f"round33: {out / 'done.json'} exists from segment {seg!r}, which closed with its exit row "
                             f"(or this run is not a later watched segment); a finished run is never run again (its "
                             f"producing segment's exit decides certification: round33_run.py certify)")
        print(f"round33: re-verifying the interrupted segment {seg}'s done.json under segment {segment}", flush=True)
    doc = admit(out, sha256, i0)
    watchdog_pid = check_watchdog(out, doc)
    if doc["kind"] in EVIDENCE_KINDS:                    # the launch row: written by the watched run, before any game
        register(out, doc["kind"], manifest_sha(out), launch=True)
    msha = manifest_sha(out)
    print(f"round33 run {doc['kind']} {doc['arm']}: {sum(len(v) for v in doc['deals']['lists'].values())} games on "
          f"{doc['workers']} workers; manifest {msha}; [machine] {machine.summary()}", flush=True)
    t0 = time.perf_counter()
    results, worker_s, played = play(out, doc)
    t1 = time.perf_counter()
    data = {"thresholds": asdict(rss.THRESHOLDS), "seed_offset": None,
            "n": sum(len(v) for v in doc["deals"]["lists"].values()), "deal_list_sha256": doc["deals"]["list_sha256"],
            "round33": {"tool": TOOL, "kind": doc["kind"], "arm": doc["arm"], "manifest_sha256": msha},
            "results": results}
    if bad := verify(out, doc, data):
        write_atomic(out, "invalid.json", json.dumps({"problems": bad}, indent=1) + "\n")
        raise SystemExit("round33: the finished run fails its checks:\n  " + "\n  ".join(bad))
    text = json.dumps(data)
    # A resumed merge can change the reported elapsed seconds. Withdraw the old, uncertified
    # results before writing the new temporary file so the two full copies never coexist.
    (out / "results.json").unlink(missing_ok=True)
    write_atomic(out, "results.json", text)
    games = sum(len(r["rows"]) for r in results)
    ck = ckpt_sha256(out)                                 # the records verify() read, bound for certify
    size = wd.tree_bytes(out)
    finished = time.perf_counter()
    done = {"manifest_sha256": msha, "kind": doc["kind"], "arm": doc["arm"], "games": games, "played": played,
            "results_sha256": hashlib.sha256(text.encode()).hexdigest(), "validity": bad, "ao_check": "pass",
            "ckpt_sha256": ck, "ckpt_set_sha256": ckpt_set_sha256(ck), "segment": segment,
            "cached": games - played, "workers": doc["workers"], "chunks": len(chunks(doc)),
            "wall_seconds": round(finished - t0, 3), "finish_seconds": round(finished - t1, 3),
            "worker_seconds": worker_time(worker_s, played)[0], "worker_s_per_game": worker_time(worker_s, played)[1],
            "bytes": size, "bytes_per_game": round(size / games, 1), "results_bytes": (out / "results.json").stat().st_size,
            "ckpt_bytes": wd.tree_bytes(out / "ckpt"), "machine": machine.summary()}
    write_atomic(out, "done.json", json.dumps(done, indent=1, sort_keys=True) + "\n", watchdog_pid)
    print(f"round33 done: {json.dumps(done, sort_keys=True)}", flush=True)
    return done


def worker_time(worker_s: float, played: int) -> tuple[float, float | None]:
    """(worker_seconds, worker_s_per_game) as done.json records them: the seconds rounded to 3 places, and the per-game
    value from those recorded seconds (one rounding on both sides, so the I0 price check recomputes it exactly)."""
    ws = round(worker_s, 3)
    return ws, (round(ws / played, 3) if played else None)


def ckpt_sha256(out: Path) -> dict[str, str]:
    """{checkpoint name: sha256 of its bytes} over every file under OUT/ckpt: `<name>.jsonl`, or finalize_panel's
    `<name>.jsonl.gz` (hashed decompressed, under the `.jsonl` name). SystemExit on any other entry, or on both forms of
    one checkpoint (as round33_step1's readers refuse them)."""
    import gzip
    got: dict[str, str] = {}
    d = Path(out) / "ckpt"
    for f in sorted(d.iterdir()) if d.is_dir() else []:
        if f.is_file() and f.name.endswith(".jsonl"):
            name, data = f.name, f.read_bytes()
        elif f.is_file() and f.name.endswith(".jsonl.gz"):
            name, data = f.name[:-3], gzip.decompress(f.read_bytes())
        else:
            raise SystemExit(f"round33: {f} is not a checkpoint (.jsonl or .jsonl.gz); the ckpt set is not exact")
        if name in got:
            raise SystemExit(f"round33: {name} is under {d} as both .jsonl and .jsonl.gz; the ckpt set is not exact")
        got[name] = hashlib.sha256(data).hexdigest()
    return got


def ckpt_set_sha256(digests: dict[str, str]) -> str:
    """sha256 of the sorted `<name>\\t<sha256>\\n` lines (Interface v2 A)."""
    return hashlib.sha256("".join(f"{k}\t{v}\n" for k, v in sorted(digests.items())).encode()).hexdigest()


def certify(out: Path) -> dict:
    """Return the validated done.json of a finished OUT."""
    done, _ = _certify(out)
    return done


def _certify(out: Path) -> tuple[dict, str]:
    """OUT's done.json and its byte hash when OUT is a finished, uncapped, valid run, else SystemExit: no capped.json or invalid.json;
    done.json bound to OUT's manifest (its kind and arm), the results.json bytes and every checkpoint (`ckpt_sha256`,
    the exact set, `ckpt_set_sha256`), with no validity problems and ao_check "pass"; and certified by the watchdog
    segment that wrote done.json (its `segment`, Sol r3 finding 1): a bounded ledger (round33_watchdog.audit) holding
    that segment's successful exit as its last row, active seconds within the manifest's time cap and no disk sample
    over the disk cap. Every record is from OUT's watched segments (fix4 property 1): the audited ledger's
    checkpoint line chain starts at 0, and its last
    exit row holds the games in results, which are the complete lines of the bound checkpoints; for an evidence run,
    the launch registry beside OUT lists exactly this OUT (basename and manifest) for its kind. Only an unwatched
    non-evidence run (no segment, no ledger) certifies without a ledger. Reads OUT and that registry alone: no git
    head, host or other path, so a copied OUT (with its registry) certifies anywhere. The one certifier: round33_step1's
    gates call it (Interface v2 A, B)."""
    out = Path(out)
    for name, why in ((wd.CAPPED, "capped"), ("invalid.json", "unresolved")):
        if (out / name).exists():
            raise SystemExit(f"round33: {out / name} exists; {out} is {why}, never certified")
    if not (out / "done.json").exists():
        raise SystemExit(f"round33: {out} has no done.json; not finished")
    receipt = (out / "done.json").read_bytes()
    done, digest = json.loads(receipt), hashlib.sha256(receipt).hexdigest()
    man = json.loads((out / "manifest.json").read_text())
    if done.get("manifest_sha256") != manifest_sha(out):
        raise SystemExit(f"round33: done.json's manifest_sha256 is not OUT's manifest ({manifest_sha(out)})")
    if not isinstance(man, dict) or man.get("kind") not in KIND_ARMS \
            or (done.get("kind"), done.get("arm")) != (man.get("kind"), man.get("arm")):
        raise SystemExit(f"round33: done.json's kind and arm {done.get('kind'), done.get('arm')} are not the "
                         f"manifest's")
    ck = ckpt_sha256(out)
    if done.get("ckpt_sha256") != ck or done.get("ckpt_set_sha256") != ckpt_set_sha256(ck):
        raise SystemExit(f"round33: the checkpoints under {out / 'ckpt'} are not the ones done.json binds "
                         f"(ckpt_sha256, ckpt_set_sha256)")
    try:
        results = (out / "results.json").read_bytes()
    except FileNotFoundError:
        import gzip

        gz = out / "results.json.gz"                      # finalize_panel.py's compressed form
        if not gz.exists():
            raise SystemExit(f"round33: {out} has no published results.json")
        results = gzip.decompress(gz.read_bytes())
    if done.get("results_sha256") != hashlib.sha256(results).hexdigest():
        raise SystemExit("round33: done.json's results_sha256 is not results.json's bytes")
    if done.get("validity") != [] or done.get("ao_check") != "pass":
        raise SystemExit(f"round33: done.json records validity {done.get('validity')} and ao_check "
                         f"{done.get('ao_check')}")
    if man["kind"] in EVIDENCE_KINDS and {(r["out"], r["manifest_sha256"]) for r in launches(out)
                                          if r["kind"] == man["kind"]} != {(out.resolve().name, manifest_sha(out))}:
        raise SystemExit(f"round33: the launch registry {out.resolve().parent / REGISTRY} does not list exactly this "
                         f"OUT ({out.resolve().name}, this manifest) for run ({man['kind']}); one launch per kind")
    seg = done.get("segment")
    if seg is None:
        if man["kind"] in EVIDENCE_KINDS or (out / wd.LEDGER).exists():
            raise SystemExit(f"round33: done.json names no watchdog segment; a run ({man['kind']}), or any OUT with a "
                             f"ledger, certifies only by the segment that produced it")
        return done, digest
    certified_ledger(out, seg, man.get("caps"), done.get("games"))
    return done, digest


def certified_ledger(out: Path, seg, caps, games) -> list[dict]:
    """The audited ledger rows of OUT when segment `seg` produced its done.json: its successful exit is the ledger's
    last row, active seconds within the time cap of `caps`, no disk sample over its disk cap, and the last exit row's
    checkpoint lines equal `games` and OUT/ckpt's complete lines. SystemExit otherwise (_certify's ledger half; Round 34
    certifies with it too)."""
    rows = wd.audit(out)                                  # SystemExit on uncertain or unbounded accounting
    ends = [r for r in rows if r["event"] == "exit" and r["segment"] == str(seg)] if type(seg) is int else []
    time_cap = caps.get("time_seconds") if isinstance(caps, dict) else None
    disk_cap = caps.get("disk_bytes") if isinstance(caps, dict) else None
    last = rows[-1]
    if ends != [last] or last["code"] != "0" or type(time_cap) is not int or Fraction(last["active"]) > time_cap:
        raise SystemExit(f"round33: done.json's segment {seg!r} has no exit row with code 0 within the manifest's time "
                         f"cap {time_cap!r} at the end of {out / wd.LEDGER} ({ends}); its producing segment did not succeed")
    if type(disk_cap) is not int or any(int(r["bytes"]) > disk_cap for r in rows):
        raise SystemExit(f"round33: {out / wd.LEDGER} is not within the manifest's disk cap {disk_cap!r}")
    if not (last["lines"] == str(games) == str(wd.ckpt_newlines(out))):
        raise SystemExit(f"round33: the last exit row holds {rows[-1]['lines']} checkpoint lines, done.json "
                         f"{games} games, OUT/ckpt {wd.ckpt_newlines(out)} lines; not all from its watched "
                         f"segments")
    return rows


def read_list_file(path: str) -> dict[str, list[int]]:
    """'agent deal' lines ('#' comments) -> agent -> deals in file order, agents in order of first appearance."""
    lists: dict[str, list[int]] = {}
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if line:
            parts = line.split()
            if len(parts) != 2 or not parts[1].isdigit():
                raise SystemExit(f"{path}:{n}: not an 'agent deal' line")
            lists.setdefault(parts[0], []).append(int(parts[1]))
    return lists


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifest", help="admit and pin OUT/manifest.json")
    m.add_argument("--out", required=True, type=Path)
    m.add_argument("--kind", required=True, choices=sorted(KIND_ARMS))
    m.add_argument("--arm", required=True)
    m.add_argument("--workers", required=True, type=int)
    m.add_argument("--time-cap", type=int, default=None, help="fixture and I0: active seconds")
    m.add_argument("--disk-cap", type=int, default=None, help="fixture and I0: bytes")
    m.add_argument("--deal-list", default=None, help="fixture and I0: a file of 'agent deal' lines")
    m.add_argument("--chunk-games", type=int, default=CHUNK_GAMES)
    r = sub.add_parser("run", help="admit OUT's manifest, play every game (resuming), write results.json and done.json")
    r.add_argument("--out", required=True, type=Path)
    r.add_argument("--manifest-sha256", default=None, help="the logged sha256 of OUT/manifest.json")
    c = sub.add_parser("certify", help="exit 0 only for a finished, uncapped, valid OUT (prints its done.json)")
    c.add_argument("--out", required=True, type=Path)
    for q in (m, r):
        q.add_argument("--i0-report", default=None, help="(a), (b1), (b2): the launch host's I0 report")
        q.add_argument("--mac-i0-report", default=None, help="(a), (b1), (b2) on Linux: the Mac's I0 report")
    a = p.parse_args(argv)
    i0 = {"report": getattr(a, "i0_report", None), "mac_report": getattr(a, "mac_i0_report", None)}
    if a.cmd == "manifest":
        if a.kind not in EVIDENCE_KINDS and (a.time_cap is None or a.disk_cap is None):
            raise SystemExit(f"round33: a {a.kind} run needs --time-cap and --disk-cap")
        lists = read_list_file(a.deal_list) if a.deal_list else None
        doc = build_manifest(a.kind, a.arm, a.workers, a.time_cap, a.disk_cap, lists, a.chunk_games, i0)
        print(f"round33 manifest {a.out / 'manifest.json'} sha256 {write_manifest(a.out, doc, i0)}")
    elif a.cmd == "certify":
        print(json.dumps(certify(a.out), sort_keys=True))
    else:
        run(a.out, a.manifest_sha256, i0)


if __name__ == "__main__":
    main()
