"""Round 32 Phase 2 launch driver: wires the frozen stage 2a modules from the pinned Phase 1 inputs to a scoring launch
(`round32/p2_launch_wiring_brief.md`; runbook `round32/p2_launch_runbook.md`). It adds no rule of its own: every check
that decides an outcome lives in the frozen modules it calls.

    python scripts/round32_p2_campaign.py record  --dir DIR --phase1-out OUT [--ledger L] [--prior-output P ...]
    python scripts/round32_p2_campaign.py units   --dir DIR
    python scripts/round32_p2_campaign.py timing  --dir DIR [--workers W] [--cap-seconds S] [--disk-cap-bytes N]
    python scripts/round32_p2_campaign.py dlog    --dir DIR [--timing-out T]
    python scripts/round32_p2_campaign.py run     --dir DIR
    python scripts/round32_p2_campaign.py compare A/campaign.json B/campaign.json

DIR is one host's campaign folder (absolute paths, so one per host). It holds:
- `campaign.json`: the pinned campaign record that `round32_p2_loaders.Pins` and `round32_p2_dispatch.py --campaign`
  read. Pins (each {path, sha256, bytes}, made from the bytes on this host):
  - `phase1_result`: the committed Phase 1 v2 result (`round32_p2_alloc.RESULT`), whose own digest must be the
    roster's (`ROSTER_DIGEST`, `round32/phase2_roster.md`) and must recompute (`round32_phase1.verify_result`);
  - `sample`: the frozen sample list (`round32_p2_alloc.SAMPLE`), whose sha256 must be the result's
    `inputs.lists.sample`;
  - `coverage`: the Phase 1 OUT's `ledger.jsonl`, the immutable acceptance record that binds each accepted game's line,
    capture parts and coverage receipt (`round32_check`, "A dispatcher OUT" comment); its sha256 must be the result's
    `inputs.snapshot.ledger_sha256`;
  - `gate`: the committed gate pin (`GATE_PIN_PATH`), {"verdict": "pass", "source", "source_sha256"}: the form
    `round32_p2_loaders.units_of` reads (a top-level "verdict"). It must name the committed replay-gate verdict
    (`GATE_PATH`, sha256 `GATE_SHA256`) beside it, which must pass (`pass` true, no failures, nothing incomplete).
    Coordinator ruling 25 Nov 2026 (option b): the frozen loader is not changed;
  - `capture_index`: `DIR/capture_index.json`, written here from `round32_check.accepted_games(OUT)` (which re-verifies
    every accepted line, capture part and coverage receipt): one entry per accepted game with its records, public and
    hidden parts pinned by the acceptance record's sha256 and the size on disk. Its paths are absolute, so its sha256 is
    per host; `compare` matches its path-free content digest (`index_content_sha`).
  Plus "ledger" (the one Phase 2 host ledger, default `DIR/ledger.jsonl`), "outputs" (the host's prior output folders
  for the disk inventory: the Phase 1 OUT and every `--prior-output`), and the driver's own fields.
- `capture_index.json`, `units.json` (UNITS, `round32_p2_units.write_units`), `units_summary.json` (prepare counts),
  `settings.json` (workers, hard cap and disk cap, fixed at the first `timing`), `timing_<n>/` (timing OUTs),
  `dlog.json` and `scoring_units.json` (`round32_p2_dlog.write_dlog`), and `run/` (the scoring OUT).

Steps:
- `record` checks the provenance above and writes the index and the record (refuses when the record exists).
- `units` writes UNITS at the full caps (every full-cap anchor prepared, no outcome) and the prepare summary: counts of
  ok and refused work units, by reason and by rule. It refuses when UNITS exists: prepare draws a fresh routing token
  per unit, so a rewrite would no longer be the manifest a timing receipt binds.
- `timing` fixes the launch settings and prints the pmset check and the exact `round32_p2_dispatch.py timing` command.
- `dlog` calls `write_dlog` with the timing receipt, the pinned ledger and the frozen frames, and prints D.
- `run` checks the D log with `round32_p2_dispatch.verify_dlog` and prints the pmset check and the run command.
- `compare` checks that two hosts' records pin the same bytes, by name and sha256.
Every step after `record` rebuilds `Pins` from the record and re-runs the provenance checks on the pinned bytes.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import re
import shlex
import socket
import sys
from pathlib import Path
from types import SimpleNamespace

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import round32_capture as rc  # noqa: E402
import round32_p2_alloc as alloc  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import round32_p2_dlog as p2dlog  # noqa: E402
import round32_p2_loaders as loaders  # noqa: E402
import round32_p2_units as p2units  # noqa: E402

ROSTER_DIGEST = "6420081d775c2f56f7c48e5c6e9b20594e3a63b29984d75501527aedc974cef2"   # round32/phase2_roster.md
GATE_SHA256 = "cfb3311e288e82508d8eb249c643f0e5335d07b962173d168f5b017407d0f054"     # the committed gate verdict
GATE_PATH = alloc.R32 / "facts" / "phase2_gate" / "replay_gate_verdict.json"
GATE_PIN_PATH = alloc.R32 / "facts" / "phase2_gate" / "gate_pin.json"         # what the record pins as "gate"
HARD_CAP_SECONDS = 6 * 3600.0          # plan section 9: Phase 2 "cap 6 Mac h"; Linux "not planned"
PARTS = loaders.PARTS
RECORD_SCHEMA = "round32-p2-campaign-v1"
INDEX_SCHEMA = "round32-p2-capture-index-v1"
CAMPAIGN, INDEX, LEDGER = "campaign.json", "capture_index.json", "ledger.jsonl"
UNITS, SUMMARY, SETTINGS = "units.json", "units_summary.json", "settings.json"
DLOG, SCORING, RUN = "dlog.json", "scoring_units.json", "run"
LEDGER_PREFIX = "ledger_prefix.bin"     # the host-ledger bytes the D log's snapshot records (stage 2b L9)
TIMING = re.compile(r"timing_(\d+)$")
PMSET = "pmset -g batt   # must print: Now drawing from 'AC Power'"


class CampaignError(ValueError):
    """A launch-driver refusal: nothing further is written."""


# ------------------------------------------------------------------------------------------------ small helpers
def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _pin_bytes(path: Path, data: bytes) -> dict:
    return {"path": str(path), "sha256": _sha(data), "bytes": len(data)}


def _write_json(path: Path, doc) -> None:
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=1, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _read_json(path: Path, what: str):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise CampaignError(f"{what} {path}: {type(e).__name__}") from None


def _sample_rows(data: bytes) -> list[dict]:
    """The sample list as `round32_p2_alloc.load_frames` reads it (a tab-separated table with a header)."""
    return list(csv.DictReader(io.StringIO(data.decode(), newline=""), delimiter="\t"))


# ------------------------------------------------------------------------------------------------ provenance
def gate_verdict(gate_bytes: bytes, gate_sha256: str, source_dir=None) -> str:
    """"pass" for the committed replay-gate verdict, else CampaignError. The verdict file is
    `round32_replay_gate`'s: {"pass": not failures and not incomplete, "failures", "incomplete", ...}. Only the
    binding PASS is wired; the fail and incomplete branches need an amendment (Sol r2 stage 2a review).

    `gate_bytes` may also be the gate pin {"verdict": "pass", "source", "source_sha256"} (module docstring): then the
    named source file beside it (in `source_dir`, default `GATE_PIN_PATH`'s folder) must hash to `gate_sha256` and
    pass, and the pin's own `source_sha256` must equal `gate_sha256`."""
    try:
        doc = json.loads(gate_bytes)
    except ValueError:
        raise CampaignError("the gate verdict is not JSON") from None
    if isinstance(doc, dict) and "verdict" in doc:
        if doc.get("verdict") != "pass" or doc.get("source_sha256") != gate_sha256 \
                or not isinstance(doc.get("source"), str) or "/" in doc["source"] or "\\" in doc["source"]:
            raise CampaignError("the gate pin is not a pass pin naming the committed verdict")
        src = Path(source_dir) if source_dir is not None else GATE_PIN_PATH.parent
        try:
            gate_bytes = (src / doc["source"]).read_bytes()
        except OSError as e:
            raise CampaignError(f"cannot read the gate pin's source verdict: {e}") from None
        return gate_verdict(gate_bytes, gate_sha256)
    if _sha(gate_bytes) != gate_sha256:
        raise CampaignError(f"the gate verdict's sha256 {_sha(gate_bytes)} is not the committed copy's {gate_sha256}")
    if not isinstance(doc, dict) or doc.get("pass") is not True or doc.get("failures") or doc.get("incomplete"):
        raise CampaignError("the replay-gate verdict is not PASS")
    return "pass"


def provenance(result_bytes: bytes, sample_bytes: bytes, coverage_bytes: bytes, gate_bytes: bytes, *,
               roster_digest: str | None = None, gate_sha256: str | None = None, gate_dir=None) -> tuple[dict, str]:
    """(the Phase 1 result, the gate verdict) after the checks that tie the four pinned files to the reviewed roster:
    the result's digest is the roster's and recomputes; the sample list and the OUT's acceptance ledger are the bytes
    the result names; the gate verdict is the committed PASS. CampaignError otherwise."""
    import round32_phase1
    roster_digest = roster_digest or ROSTER_DIGEST
    try:
        result = json.loads(gzip.decompress(result_bytes))
    except (OSError, EOFError, ValueError):
        raise CampaignError("the Phase 1 result is not gzipped JSON") from None
    if not isinstance(result, dict) or result.get("digest") != roster_digest:
        raise CampaignError(f"the Phase 1 result digest {result.get('digest') if isinstance(result, dict) else None!r}"
                            f" is not the roster's {roster_digest}")
    if not round32_phase1.verify_result(result):
        raise CampaignError("the Phase 1 result does not hash to its own digest (altered body)")
    try:
        lists, snap = result["inputs"]["lists"], result["inputs"]["snapshot"]
    except (KeyError, TypeError):
        raise CampaignError("the Phase 1 result names no input digests") from None
    if _sha(sample_bytes) != lists.get("sample"):
        raise CampaignError("the sample list is not the one the Phase 1 result names")
    if _sha(coverage_bytes) != snap.get("ledger_sha256"):
        raise CampaignError("the Phase 1 OUT's acceptance ledger is not the one the Phase 1 result's snapshot names")
    return result, gate_verdict(gate_bytes, gate_sha256 or GATE_SHA256, gate_dir)


# ------------------------------------------------------------------------------------------------ capture index
def capture_index(out: Path, games: dict) -> dict:
    """The capture index of an OUT's accepted games (`round32_check.accepted_games(out)`, already re-verified): each
    present records, public and hidden part pinned by its acceptance record's sha256 and its size on disk. A part the
    record binds absent is left out (that game then gives a refused row through `docs_of`)."""
    entries = []
    for (copy_, deal), g in sorted(games.items()):
        row = g["ledger"]
        absent = set(row.get("absent") or [])
        parts = {}
        for name in PARTS:
            meta = (row.get("parts") or {}).get(name)
            if not isinstance(meta, dict) or name in absent:
                continue
            path = (Path(g["capture_dir"]) / str(meta["file"])).resolve()
            size = path.stat().st_size
            if meta.get("bytes") is not None and int(meta["bytes"]) != size:
                raise CampaignError(f"game {copy_}:{deal} part {name}: {size} bytes on disk, the record says "
                                    f"{meta['bytes']}")
            parts[name] = {"path": str(path), "sha256": meta["sha256"], "bytes": size}
        entries.append({"copy": int(copy_), "deal": int(deal), "parts": parts})
    return {"schema": INDEX_SCHEMA, "out": str(out), "games": entries}


def index_content_sha(index: dict) -> str:
    """The host-independent digest of a capture index: every path relative to its OUT."""
    out = index["out"]
    games = [{"copy": g["copy"], "deal": g["deal"],
              "parts": {p: {"rel": os.path.relpath(m["path"], out), "sha256": m["sha256"], "bytes": m["bytes"]}
                        for p, m in g["parts"].items()}} for g in index["games"]]
    return rc.sha({"schema": index["schema"], "games": games})


# ------------------------------------------------------------------------------------------------ record
def _forbidden_ledgers(out: Path) -> set[str]:
    import round32_dispatch
    return {os.path.realpath(str(out / "ledger.jsonl")), os.path.realpath(str(round32_dispatch.HOST_LEDGER))}


def make_record(directory, phase1_out, *, ledger=None, prior_outputs=(), result=alloc.RESULT, sample=alloc.SAMPLE,
                gate=GATE_PIN_PATH, roster_digest: str | None = None, gate_sha256: str | None = None) -> dict:
    """Write `DIR/capture_index.json` and `DIR/campaign.json` for this host (module docstring); returns the record."""
    import round32_check
    d = Path(directory).expanduser().resolve()
    if (d / CAMPAIGN).exists():
        raise CampaignError(f"{d / CAMPAIGN} exists: a campaign record is written once")
    out = Path(phase1_out).expanduser().resolve()
    files = {"phase1_result": Path(result).expanduser().resolve(), "sample": Path(sample).expanduser().resolve(),
             "coverage": out / "ledger.jsonl", "gate": Path(gate).expanduser().resolve()}
    try:
        data = {k: p.read_bytes() for k, p in files.items()}
    except OSError as e:
        raise CampaignError(f"cannot read a pinned input: {e}") from None
    phase1, verdict = provenance(data["phase1_result"], data["sample"], data["coverage"], data["gate"],
                                 roster_digest=roster_digest, gate_sha256=gate_sha256, gate_dir=files["gate"].parent)
    games = round32_check.accepted_games(out, "block")
    want = phase1["inputs"]["snapshot"].get("games")
    if len(games) != want:
        raise CampaignError(f"the OUT accepts {len(games)} games, the Phase 1 result's snapshot {want}")
    index = capture_index(out, games)
    led = Path(ledger).expanduser() if ledger else d / LEDGER
    led = Path(os.path.realpath(str(led)))
    if str(led) in _forbidden_ledgers(out):
        raise CampaignError(f"{led} is a Phase 1 ledger, not a Phase 2 host ledger")
    outputs = list(dict.fromkeys([str(out), *(os.path.realpath(os.path.expanduser(str(p)))
                                              for p in prior_outputs)]))
    d.mkdir(parents=True, exist_ok=True)
    led.parent.mkdir(parents=True, exist_ok=True)
    index_bytes = json.dumps(index, sort_keys=True, separators=(",", ":")).encode()
    _write_bytes(d / INDEX, index_bytes)
    record = {k: _pin_bytes(files[k], data[k]) for k in files}
    record.update({
        "schema": RECORD_SCHEMA, "capture_index": _pin_bytes(d / INDEX, index_bytes), "ledger": str(led),
        "outputs": outputs, "host": socket.gethostname(), "phase1_out": str(out), "gate_verdict": verdict,
        "roster_digest": phase1["digest"], "capture_index_content_sha256": index_content_sha(index),
        "accepted_games": len(games),
        "paths": {"dir": str(d), "units": str(d / UNITS), "units_summary": str(d / SUMMARY),
                  "settings": str(d / SETTINGS), "dlog": str(d / DLOG), "scoring_units": str(d / SCORING),
                  "run_out": str(d / RUN)}})
    loaders.Pins(record)                                 # every pin holds before the record is written
    _write_json(d / CAMPAIGN, record)
    return record


def _write_bytes(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# ------------------------------------------------------------------------------------------------ the campaign
def load(directory, *, roster_digest: str | None = None, gate_sha256: str | None = None) -> SimpleNamespace:
    """The campaign of DIR: the record, `Pins` (every pin re-checked), the provenance re-checked on the pinned bytes,
    the Phase 1 result, the sample rows and the gate verdict. CampaignError (or PinError) refuses."""
    d = Path(directory).expanduser().resolve()
    record = _read_json(d / CAMPAIGN, "campaign record")
    if record.get("schema") != RECORD_SCHEMA:
        raise CampaignError(f"{d / CAMPAIGN} is not a {RECORD_SCHEMA} record")
    if record.get("host") != socket.gethostname():
        raise CampaignError(f"the record is {record.get('host')!r}'s; this host is {socket.gethostname()!r}")
    pins = loaders.Pins(record)
    phase1, verdict = provenance(pins.read("phase1_result"), pins.read("sample"), pins.read("coverage"),
                                 pins.read("gate"), roster_digest=roster_digest, gate_sha256=gate_sha256,
                                 gate_dir=Path(record["gate"]["path"]).parent)
    return SimpleNamespace(dir=d, record=record, pins=pins, phase1=phase1, gate=verdict,
                           sample_rows=_sample_rows(pins.read("sample")))


def summarize(rows: list[dict]) -> dict:
    """Counts of ok and refused work units, by refusal reason and by rule (no outcome exists at this step)."""
    def tally(rs):
        reasons: dict[str, int] = {}
        for r in rs:
            if not r["ok"]:
                reasons[str(r["reason"])] = reasons.get(str(r["reason"]), 0) + 1
        return {"ok": sum(1 for r in rs if r["ok"]), "refused": sum(1 for r in rs if not r["ok"]),
                "by_reason": dict(sorted(reasons.items()))}
    rules = sorted({r["rule"] for r in rows}, key=alloc.rule_order)
    return {"work_units": len(rows), **tally(rows),
            "by_rule": {rule: tally([r for r in rows if r["rule"] == rule]) for rule in rules}}


def write_units(directory, *, check=alloc.check_roster, **expect) -> dict:
    """UNITS at the full caps and its prepare summary (module docstring); returns the summary."""
    c = load(directory, **expect)
    path = c.dir / UNITS
    if path.exists():
        raise CampaignError(f"{path} exists: UNITS is written once (prepare draws fresh routing tokens)")
    p2units.write_units(c.phase1, path, sample_rows=c.sample_rows, docs_of=loaders.docs_of(c.pins), gate=c.gate,
                        check=check)
    data = path.read_bytes()
    rows = json.loads(data)
    summary = {**summarize(rows), "units_sha256": rc.sha(rows), "units_file_sha256": _sha(data),
               "units_bytes": len(data),
               "gate": c.gate, "host": socket.gethostname()}
    _write_json(c.dir / SUMMARY, summary)
    return summary


def _units(c) -> list[dict]:
    """UNITS as `write_units` left it (its file digest is the summary's)."""
    summary = _read_json(c.dir / SUMMARY, "units summary")
    try:
        data = (c.dir / UNITS).read_bytes()
    except OSError:
        raise CampaignError(f"{c.dir / UNITS} is missing: run the units step") from None
    if _sha(data) != summary.get("units_file_sha256"):
        raise CampaignError(f"{c.dir / UNITS} is not the file the units step wrote")
    return json.loads(data)


def _settings(c, workers=None, cap_seconds=None, disk_cap_bytes=None, *, fix: bool = False) -> dict:
    """The launch settings, fixed once at the first `timing` (verify_dlog refuses another worker count or hard cap
    after the timing charge): with `fix`, write them if absent; a value given that differs refuses."""
    path = c.dir / SETTINGS
    if path.exists():
        s = _read_json(path, "settings")
        given = {"workers": workers, "cap_seconds": None if cap_seconds is None else float(cap_seconds),
                 "disk_cap_bytes": disk_cap_bytes}
        if diff := [k for k, v in given.items() if v is not None and v != s[k]]:
            raise CampaignError(f"{path} fixes {', '.join(f'{k}={s[k]}' for k in diff)}; the settings do not change "
                                "after the first timing step")
    elif fix:
        import machine
        s = {"workers": int(workers or machine.recommended_workers()),
             "cap_seconds": float(HARD_CAP_SECONDS if cap_seconds is None else cap_seconds),
             "disk_cap_bytes": int(dispatch.DISK_CAP if disk_cap_bytes is None else disk_cap_bytes),
             "host": socket.gethostname(), "python": sys.executable}
        if s["workers"] < 1 or not 0 < s["cap_seconds"] <= HARD_CAP_SECONDS or \
                not 0 < s["disk_cap_bytes"] <= dispatch.DISK_CAP:
            raise CampaignError(f"settings out of range: {s} (plan 9: no cap rises above {HARD_CAP_SECONDS} s or "
                                f"{dispatch.DISK_CAP} bytes without a reviewed amendment)")
        _write_json(path, s)
    else:
        raise CampaignError(f"{path} is missing: run the timing step first")
    if s["host"] != socket.gethostname() or s["python"] != sys.executable:
        raise CampaignError(f"the settings were fixed on {s['host']} with {s['python']}; run every step on that host "
                            "with that interpreter (the receipt binds the runtime)")
    return s


def _timing_outs(d: Path) -> list[Path]:
    found = [(int(m.group(1)), p) for p in d.iterdir() if p.is_dir() and (m := TIMING.match(p.name))]
    return [p for _, p in sorted(found)]


def _command(s: dict, mode: str, c, *extra: str) -> list[str]:
    return [s["python"], str(SCRIPTS / "round32_p2_dispatch.py"), mode, "--campaign", str(c.dir / CAMPAIGN), *extra,
            "--workers", str(s["workers"]), "--cap-seconds", repr(s["cap_seconds"]),
            "--disk-cap-bytes", str(s["disk_cap_bytes"])]


def _pmset_line() -> str:
    if sys.platform == "darwin":
        return PMSET
    return "# Linux: no battery check; plan section 9 plans Phase 2 on the Mac only (Linux 'not planned')"


def timing(directory, *, workers=None, cap_seconds=None, disk_cap_bytes=None, **expect) -> list[str]:
    """Fix the launch settings and return the timing command (module docstring). The timing OUT is the first
    `DIR/timing_<n>` without a receipt (the dispatcher refuses an OUT that holds one)."""
    c = load(directory, **expect)
    _units(c)
    s = _settings(c, workers, cap_seconds, disk_cap_bytes, fix=True)
    outs = _timing_outs(c.dir)
    free = [p for p in outs if not (p / "timing_receipt.json").exists()]
    out = free[0] if free else c.dir / f"timing_{1 + max([int(TIMING.match(p.name).group(1)) for p in outs] or [0])}"
    return _command(s, "timing", c, "--units", str(c.dir / UNITS), "--out", str(out))


def write_dlog(directory, *, timing_out=None, **expect) -> dict:
    """`round32_p2_dlog.write_dlog` with the timing receipt, the pinned host ledger and the frozen frames; writes
    `dlog.json` and, unless a shortfall, `scoring_units.json`. Refuses when `dlog.json` exists."""
    c = load(directory, **expect)
    s = _settings(c)
    if (c.dir / DLOG).exists():
        raise CampaignError(f"{c.dir / DLOG} exists: the D log is written once")
    units = _units(c)
    if timing_out is None:
        with_receipt = [p for p in _timing_outs(c.dir) if (p / "timing_receipt.json").exists()]
        timing_out = with_receipt[-1] if with_receipt else None
    receipt = None
    if timing_out is not None:
        rpath = Path(timing_out) / "timing_receipt.json"
        if rpath.exists():
            receipt = _read_json(rpath, "timing receipt")
        elif Path(timing_out).exists() and not (Path(timing_out) / "exit.json").exists():
            raise CampaignError(f"{timing_out} has no receipt and no exit marker: is the timing launch still running?")
    frames = alloc.frames(c.phase1, c.sample_rows)
    allocation = alloc.allocate(frames)
    dl = p2dlog.write_dlog(receipt, c.pins.ledger, allocation, frames=frames, units=units,
                           units_of=loaders.units_of(c.pins, c.gate), cap_seconds=s["cap_seconds"],
                           workers=s["workers"], out=c.dir / DLOG, units_out=c.dir / SCORING)
    _write_bytes(c.dir / LEDGER_PREFIX, _ledger_prefix(c.pins.ledger, dl))
    return dl


def _ledger_prefix(ledger, dl: dict) -> bytes:
    """The first `bytes` of the host ledger, which must hash to the D log's recorded snapshot. The loader
    (`round32_p2_load.check_ledger_prefix`, stage 2b L9) needs exactly these bytes after later charges append."""
    p = Path(ledger)
    snap = dl.get("ledger") or {}
    data = (p.read_bytes() if p.exists() else b"")[:snap.get("bytes", -1)]
    if len(data) != snap.get("bytes") or _sha(data) != snap.get("sha256"):
        raise CampaignError("the host ledger no longer starts with the D log's snapshot: the ledger prefix cannot "
                            "be saved")
    return data


def _check_prefix(d: Path, dl: dict) -> None:
    path = d / LEDGER_PREFIX
    if not path.exists():
        raise CampaignError(f"{path} is missing: the ledger prefix is saved by `dlog`")
    data = path.read_bytes()
    snap = dl.get("ledger") or {}
    if len(data) != snap.get("bytes") or _sha(data) != snap.get("sha256"):
        raise CampaignError(f"{path} is not the ledger prefix the D log's snapshot records")


def run(directory, **expect) -> list[str]:
    """The run command, after `round32_p2_dispatch.verify_dlog` accepts the D log and the scoring units."""
    c = load(directory, **expect)
    s = _settings(c)
    dlog = _read_json(c.dir / DLOG, "D log")
    if dlog.get("shortfall") is not False:
        raise CampaignError("the D log records a timing shortfall: there is no scoring launch")
    _check_prefix(c.dir, dlog)
    scoring = _read_json(c.dir / SCORING, "scoring units")
    dispatch.verify_dlog(dlog, scoring, SimpleNamespace(workers=s["workers"], cap_seconds=s["cap_seconds"],
                                                        ledger=str(c.pins.ledger)))
    return _command(s, "run", c, "--units", str(c.dir / SCORING), "--d-log", str(c.dir / DLOG),
                    "--out", str(c.dir / RUN))


# ------------------------------------------------------------------------------------------------ compare
def _index_bytes(record: dict, record_path: Path) -> bytes:
    """The record's capture index bytes: at its pinned path, else `capture_index.json` beside the record file (a copy
    from the other host); either must match the pin."""
    pin = record["capture_index"]
    for p in (Path(pin["path"]), record_path.parent / INDEX):
        if p.is_file():
            data = p.read_bytes()
            if _sha(data) == pin["sha256"] and len(data) == pin["bytes"]:
                return data
    raise CampaignError(f"{record_path}: no copy of its capture index matching the pin (copy {INDEX} beside it)")


def compare(a_path, b_path) -> list[str]:
    """Differences between two hosts' records: every pin but the capture index by sha256 and size; the capture
    index by its path-free content digest, recomputed from its bytes. Empty when the two pin the same artifacts."""
    a_path, b_path = Path(a_path), Path(b_path)
    a, b = _read_json(a_path, "campaign record"), _read_json(b_path, "campaign record")
    diffs = []
    for name in loaders.PINNED:
        if name == "capture_index":
            continue
        pa, pb = a.get(name) or {}, b.get(name) or {}
        if (pa.get("sha256"), pa.get("bytes")) != (pb.get("sha256"), pb.get("bytes")) or not pa.get("sha256"):
            diffs.append(f"{name}: {pa.get('sha256')} ({pa.get('bytes')} B) vs "
                         f"{pb.get('sha256')} ({pb.get('bytes')} B)")
    contents = []
    for rec, path in ((a, a_path), (b, b_path)):
        idx = json.loads(_index_bytes(rec, path))
        got = index_content_sha(idx)
        if got != rec.get("capture_index_content_sha256"):
            diffs.append(f"{path}: the capture index content digest is {got}, the record says "
                         f"{rec.get('capture_index_content_sha256')}")
        contents.append(got)
    if contents[0] != contents[1]:
        diffs.append(f"capture_index content: {contents[0]} vs {contents[1]}")
    return diffs


# ------------------------------------------------------------------------------------------------ CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="step", required=True)
    r = sub.add_parser("record")
    r.add_argument("--dir", required=True)
    r.add_argument("--phase1-out", required=True)
    r.add_argument("--ledger")
    r.add_argument("--prior-output", action="append", default=[])
    for name in ("units", "timing", "dlog", "run"):
        p = sub.add_parser(name)
        p.add_argument("--dir", required=True)
        if name == "timing":
            p.add_argument("--workers", type=int)
            p.add_argument("--cap-seconds", type=float)
            p.add_argument("--disk-cap-bytes", type=int)
        if name == "dlog":
            p.add_argument("--timing-out")
    cp = sub.add_parser("compare")
    cp.add_argument("a")
    cp.add_argument("b")
    a = ap.parse_args(argv)
    try:
        if a.step == "record":
            rec = make_record(a.dir, a.phase1_out, ledger=a.ledger, prior_outputs=a.prior_output)
            for name in loaders.PINNED:
                print(f"{name}\t{rec[name]['sha256']}\t{rec[name]['bytes']}\t{rec[name]['path']}")
            print(f"capture_index_content\t{rec['capture_index_content_sha256']}\t{rec['accepted_games']} games")
            print(f"ledger\t{rec['ledger']}\noutputs\t{rec['outputs']}")
        elif a.step == "units":
            print(json.dumps(write_units(a.dir), indent=1))
        elif a.step == "timing":
            import machine
            cmd = timing(a.dir, workers=a.workers, cap_seconds=a.cap_seconds, disk_cap_bytes=a.disk_cap_bytes)
            print(f"# {machine.summary()}\n{_pmset_line()}\n{shlex.join(cmd)}")
        elif a.step == "dlog":
            d = write_dlog(a.dir, timing_out=a.timing_out)
            print(json.dumps({k: d[k] for k in ("D", "loss_cap", "clear_cap", "work_units", "forecast_seconds",
                                                "shortfall", "remaining_cap_seconds", "workers", "host")}, indent=1))
        elif a.step == "run":
            cmd = run(a.dir)
            print(f"# the D log verifies\n{_pmset_line()}\n{shlex.join(cmd)}")
        else:
            diffs = compare(a.a, a.b)
            for x in diffs:
                print("DIFFERENT", x)
            print("the two records pin the same artifacts" if not diffs else "the records DIFFER")
            return 1 if diffs else 0
    except (ValueError, OSError) as e:          # CampaignError, PinError, or a frozen writer's refusal
        print(f"round32_p2_campaign: refused: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
