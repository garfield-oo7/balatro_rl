"""shop13 evaluation side (notes/decisions/rust_port/shop13_plan.md sections 2 and 5): pins, the twelve expected
identities, validity of the panel, recording from the validated bytes, and the readout (the exposure gate on the
late-start logs, P with its verdict, the descriptive contrasts and diagnostics). Plays nothing, trains nothing, never
calls git. `verify-pins` and `expected` need the engine (digest, model hashes); `record` needs it to write rows;
validity and readout read JSON only.

    shop13_check.py verify-pins --pins FINALS.sha256 [--shop12-results S12.json]
    shop13_check.py expected    --out out/E13.json
    shop13_check.py validity    --results R.json [R2.json ...] --expected out/E13.json [--out-dir DIR]
    shop13_check.py record      --validity DIR/validity.json --results R.json --data-out data/jackdaw_0.2.3
                                [--entry "shop13 late starts"] [--ownshop-name +ownshop] [--overwrite]
    shop13_check.py readout     --results R.json --late-logs L1.jsonl L2.jsonl L3.jsonl [--validity DIR/validity.json]
                                [--shop12-results S12.json] [--out-dir DIR]

**Cells.** Agents `shop13l_sK+ov2` (the late-start arm: shop12c_sK continued +1M with late-game training starts) and
`shop13c_sK+ov2` (the control: the same continuation without them), K = 1-3, each on arms A and AO: twelve cells named
as `rust_shop_panel.record` names the rows (`shop13l_s1+ov2`, `shop13l_s1+ov2+shopAO`, ...), from one panel
results.json.

**verify-pins (exit 0 / 1).** The six finals `runs/.../{shop13l,shop13c}_sK/final.zip` against --pins (`<sha256>
<path>` lines; a path is matched by its `<run>_sK/final.zip` suffix, absolute or relative; each of the six exactly once,
no other line); `public_view.digest()` equal to shop10's frozen v2 digest. Optional, for the descriptive readout only:
shop12's panel results.json (on the Mac ~/jru/shop12_run/out/panel/results.json) against the `panel/results.json` line
of rust_port/shop12/results/results.sha256.

**expected (exit 0 written, 1 refused).** The twelve identities `rust_shop_panel.identity()` gives at the run commit,
each agent's registry path its `<run>_sK/final.zip`; per agent the AO identity without its `ao` block equals the A
identity, neither carries `lh`, and shop13l_sK and shop13c_sK have different model hashes.

**validity (exit 0 PASS, 1 FAIL).** Exactly one job per cell over the --results files; per cell: deals 100000-100299 once
each, masked_taken 0, no dead end, one game_end row per deal and none truncated, AO's step and firing accounting on the
AO arm (`shop11_check.accounting_failures`, keyed on the arm's flags); the identity equal to E13's; within a copy the A
and AO cell of an agent share the model hash, and shop13l's differs from shop13c's. Writes validity.json and
validity.txt into --out-dir (default: the folder of the first results file); the text also goes to stdout.

**record.** Only from a PASS validity of this tool and the results files it hashed (each read once: the hashed bytes are
the recorded bytes): `rust_shop_panel.record` of the twelve cells with arm A exported (+ov2 agents have no plain row),
then a re-hash (unchanged or exit 1).

**readout (exit 0 written, 1 refused).** Plan section 5, blinds beaten, every difference deal-paired:
- Gate (exposure): per copy K, share = late_steps / total_steps of `shop13l_sK/late_starts.jsonl` (the
  `late_starts.LateStartLayer` log; the copy is read from the `shop13l_sK/` path component) >= 0.15 (AM1, plan section 8; was 0.25), summed as
  `late_starts.exposure` sums it: the last `totals` row of each process segment, a segment ending where total_steps
  drops (a `--resume` appends to the same file). A copy missing, named twice, or a log without a `totals` row is
  refused. Below the gate in any copy: INADEQUATE EXPOSURE, no verdict; every number is still printed. Per copy also
  the late starts, the bank-index range, the ante histogram of the late starts, and the episodes ended (late / all).
- P = shop13l+AO minus shop13c+AO: per copy d with its CI and the copies-mean per deal D with 1.96 x sd (ddof 1) /
  sqrt(300) (logs/shop01c_primary.py, `shop11_check.contrast`). Gate met: HELPS when the lower end > 0 (subject to the
  loophole review, a separate manual step), HURTS when the upper end < 0, else NO MEASURED READING.
- Descriptive (no rule): arm A (shop13l - shop13c); shop13l+AO minus the recorded shop12c_sK+ov2 AO cells (shop12's
  results.json, checked against its pin) when --shop12-results is given; Antes 1-4 blinds (per deal the blind-stream
  rows with ante <= 4 and outcome `beaten`) per cell and shop13l - shop13c per arm; blinds from Ante 5 on among games
  that reach Ante 5 (per deal the blind-stream rows with ante >= 5 and outcome `beaten`, averaged over the deals with
  any blind-stream row at ante >= 5; the count of such games beside it) per cell, and shop13l - shop13c per arm as
  plain means (unpaired, no CI); per cell wins, games at 18+ blinds, final-ante histogram, mean steps, shop and
  hand-phase action counts (`shop11_check.diagnostics`).
With --validity, the results files must be the ones that PASS validity hashed and every per-deal blinds value must equal
the validated one. Writes readout.json and readout.txt into --out-dir (default: the folder of the first results file),
never over an existing readout; the text also goes to stdout.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop09_check as sc  # noqa: E402  (read-only reuse: names, canonical identities, ci, results loader)
import shop10_check as s10  # noqa: E402  (read-only reuse: coverage, canonical file form, the frozen digest, RUNS)
import shop11_check as s11  # noqa: E402  (read-only reuse: accounting, contrast, diagnostics)

COPIES = (1, 2, 3)
RUNS_NEW = ("shop13l", "shop13c")                     # late-start arm first
EVAL_ARMS = ("A", "AO")
PANEL = range(100_000, 100_300)
EARLY_ANTE = 4                                        # Antes 1-4: early; Ante 5 on: late
GATE_MIN = 0.15                                       # late_steps / total_steps of shop13l_sK, every copy
RUNS = s10.RUNS
NOTES = ROOT / "notes" / "decisions" / "rust_port"
SHOP12_PIN = NOTES / "shop12" / "results" / "results.sha256"
SHOP12_PIN_SUFFIX = "panel/results.json"
EXPECTED_TOOL, VALIDITY_TOOL, READOUT_TOOL = "shop13_check expected", "shop13_check validity", "shop13_check readout"
DEFAULT_ENTRY = "shop13 late starts"
HELPS, HURTS, NMR, INADEQUATE = "HELPS", "HURTS", "NO MEASURED READING", "INADEQUATE EXPOSURE"
LOG_RE = re.compile(r"(?:^|/)shop13l_s([123])/")

Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt


# ------------------------------------------------------------------------------------------------ names
def agent(run: str, k: int) -> str:
    return f"{run}_s{k}+ov2"


def cell(run: str, k: int, arm: str) -> str:
    return sc.cell_name(agent(run, k), arm)


def all_cells() -> list[str]:
    return [cell(run, k, arm) for k in COPIES for run in RUNS_NEW for arm in EVAL_ARMS]


def model_path(run: str, k: int) -> str:
    return f"{RUNS}/{run}_s{k}/final.zip"


def strip_ao(ident) -> dict:
    return {k: v for k, v in (ident or {}).items() if k != "ao"}


# ------------------------------------------------------------------------------------------------ pins
def pin_lines(path: Path) -> list[tuple[str, str]]:
    """[(sha256, path field)] of a sha256sum file, blank lines skipped."""
    out = []
    for line in Path(path).read_text().splitlines():
        if line.strip():
            parts = line.split()
            out.append((parts[0], parts[-1]))
    return out


def pin_for(path: Path, suffix: str) -> str:
    """The sha256 of the single line of a pin file whose path ends with `suffix`; Refused when none or several."""
    hits = [s for s, p in pin_lines(path) if p == suffix or p.endswith("/" + suffix)]
    if len(hits) != 1:
        raise Refused(f"{rel(path)}: {len(hits)} lines for {suffix} (need exactly one)")
    return hits[0]


def finals_failures(pins: Path, seen: list[str]) -> list[str]:
    """The six finals against --pins: each `<run>_sK/final.zip` exactly once, no other line, the file's sha256 equal."""
    bad, lines = [], pin_lines(pins)
    want = {f"{run}_s{k}/final.zip": model_path(run, k) for run in RUNS_NEW for k in COPIES}
    used = collections.Counter()
    for sha, p in lines:
        key = next((w for w in want if p in (w, want[w]) or p.endswith("/" + w)), None)
        if key is None:
            bad.append(f"{rel(pins)}: unexpected line for {p}")
            continue
        used[key] += 1
        f = resolve(want[key])
        got = sha256_file(f) if f.exists() else None
        seen.append(f"{want[key]} sha256 {got} (pin {sha})")
        if got != sha:
            bad.append(f"{want[key]}: sha256 {str(got)[:16]} is not the pinned {sha[:16]}")
    for w in want:
        if used[w] != 1:
            bad.append(f"{rel(pins)}: {used[w]} lines for {w} (need exactly one)")
    return bad


def load_pinned_json(path: Path, pin_file: Path, suffix: str) -> tuple[dict, str]:
    """(parsed document, sha256) of a results.json whose sha256 equals its pin line; Refused otherwise."""
    path = Path(path)
    if not path.exists():
        raise Refused(f"{rel(path)}: not found")
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    want = pin_for(pin_file, suffix)
    if sha != want:
        raise Refused(f"{rel(path)}: sha256 {sha[:16]} is not the pinned {want[:16]} ({rel(pin_file)})")
    return json.loads(raw), sha


def load_shop12(path: Path) -> tuple[dict[int, dict], str]:
    """({K: shop12c_sK+ov2 AO job} of shop12's panel results.json, its sha256), checked against SHOP12_PIN (read at
    call time); Refused unless each of the three jobs is there exactly once."""
    doc, sha = load_pinned_json(path, SHOP12_PIN, SHOP12_PIN_SUFFIX)
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in doc["results"])
    out, bad = {}, []
    for k in COPIES:
        x = (f"shop12c_s{k}+ov2", "AO")
        if got[x] != 1:
            bad.append(f"shop12 results: {got[x]} jobs {x}")
        else:
            out[k] = next(j for j in doc["results"] if (j.get("agent"), j.get("arm")) == x)
    if bad:
        raise Refused(bad)
    return out, sha


def cmd_verify_pins(a) -> int:
    seen: list[str] = []
    try:
        bad = finals_failures(resolve(a.pins), seen)
    except OSError as e:
        bad = [f"--pins unreadable: {e!r}"]
    try:
        import public_view as pv
        d = pv.digest()
        seen.append(f"public_view.digest() {d}")
        if d != s10.V2_DIGEST:
            bad.append(f"public_view.digest() {d[:16]} is not shop10's frozen {s10.V2_DIGEST[:16]}")
    except ImportError as e:
        bad.append(f"public_view not importable: {e!r}")
    if a.shop12_results:
        p12 = resolve(a.shop12_results)
        try:
            _, sha = load_shop12(p12)
            seen.append(f"{rel(p12)} sha256 {sha} (pin {rel(SHOP12_PIN)})")
        except (Refused, OSError, ValueError) as e:
            bad += e.reasons if isinstance(e, Refused) else [f"shop12 results unreadable: {e!r}"]
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"verify-pins: {'PASS' if not bad else 'FAIL'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ expected
def pair_failures(idents: dict) -> list[str]:
    """Within each copy: each agent's AO identity without `ao` equals its A identity (so the model hash too), neither
    carries `lh`, A has no `ao`; shop13l's model hash differs from shop13c's. `idents` maps cell name to identity."""
    bad = []
    for k in COPIES:
        h = {}
        for run in RUNS_NEW:
            ia, io = idents.get(cell(run, k, "A")) or {}, idents.get(cell(run, k, "AO")) or {}
            n = agent(run, k)
            if ia.get("model_sha256") != io.get("model_sha256") or not ia.get("model_sha256"):
                bad.append(f"{n}: arms A and AO do not share one model hash ({str(ia.get('model_sha256'))[:16]} vs "
                           f"{str(io.get('model_sha256'))[:16]})")
            if "ao" not in io or "ao" in ia:
                bad.append(f"{n}: AO's config must be in the AO identity only")
            if "lh" in ia or "lh" in io:
                bad.append(f"{n}: an identity carries an lh block (shop13 plays no LH arm)")
            if canonical(strip_ao(io)) != canonical(ia):
                bad.append(f"{n}: the AO identity without ao differs from A's in {sc.differing_keys(strip_ao(io), ia)}")
            h[run] = ia.get("model_sha256")
        if h["shop13l"] and h["shop13l"] == h["shop13c"]:
            bad.append(f"copy {k}: shop13l and shop13c have the same model hash {h['shop13l'][:16]}")
    return bad


def cmd_expected(a) -> int:
    import rust_shop_panel as rsp
    cells = {}
    for run in RUNS_NEW:
        for k in COPIES:
            path, flags = rsp.agent_row(agent(run, k))
            if path != model_path(run, k):
                print(f"REFUSED {agent(run, k)}: registry model {path} is not {model_path(run, k)}\n"
                      "expected: nothing written")
                return 1
            for arm in EVAL_ARMS:
                cells[cell(run, k, arm)] = rsp.identity(path, flags, arm)
    bad = pair_failures(cells)
    if bad:
        print("\n".join(f"REFUSED {b}" for b in bad) + "\nexpected: nothing written")
        return 1
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json({"tool": EXPECTED_TOOL, "cells": cells}))
    print(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)}); {len(cells)} cells")
    return 0


# ------------------------------------------------------------------------------------------------ validity
def structure(jobs: list[dict]) -> tuple[dict[str, dict], list[str]]:
    """{cell name: job} when the jobs are exactly one per cell; else ({}, reasons)."""
    want = {(agent(run, k), arm) for run in RUNS_NEW for k in COPIES for arm in EVAL_ARMS}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if dup := sorted(x for x, n in got.items() if n > 1):
        bad.append(f"duplicate jobs: {dup}")
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs (only shop13l/shop13c_s1-3+ov2, arms A and AO): {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs: {missing}")
    if bad:
        return {}, bad
    return {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}, []


def out_dir(a) -> Path:
    return resolve(a.out_dir) if a.out_dir else resolve(a.results[0]).parent


def write_text(path: Path, lines: list[str]) -> None:
    text = "\n".join(lines) + "\n"
    print(text, end="")
    path.write_text(text)


def validity_doc(jobs: list[dict], files: list[dict], expected: dict, epath: Path) -> tuple[dict, list[str]]:
    """(validity JSON, text lines) of the jobs against the expected identities."""
    out = {"tool": VALIDITY_TOOL, "results": files, "seeds": [PANEL.start, PANEL.stop], "structure_failures": [],
           "expected": {"path": rel(epath), "sha256": sha256_file(epath) if epath.exists() else None},
           "cells": {}, "status": "FAIL"}
    cells, bad = structure(jobs)
    out["structure_failures"] = list(bad)
    lines = []
    for n in all_cells() if cells else ():
        job = cells[n]
        ident = job.get("identity")
        try:
            b = s11.accounting_failures(n, job, PANEL)
        except (KeyError, TypeError, ValueError) as e:
            b = [f"{n}: malformed job, a field the accounting reads is missing or wrong ({e!r})"]
        b += sc.identity_mismatch(n, ident, expected.get(n))
        rows = job.get("rows", [])
        out["cells"][n] = {"agent": job["agent"], "arm": job["arm"], "valid": not b, "failures": b, "games": len(rows),
                           "model_sha256": (ident or {}).get("model_sha256"),
                           "identity_sha256": sc.identity_sha256(ident),
                           "blinds": {str(int(r["seed"])): r["blinds"] for r in rows}}
        lines.append(f"{n}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(rows)}, masked_taken "
                     f"{sum(int(r.get('masked_taken', 0)) for r in rows)}, dead ends "
                     f"{sum(int(r.get('dead_end', 0)) for r in rows)}, truncated "
                     f"{sum(1 for g in job.get('game_end', []) if g.get('outcome') == 'truncated')}")
        bad += b
    if cells:
        pb = pair_failures({n: j.get("identity") for n, j in cells.items()})
        out["pair_failures"] = pb
        bad += pb
    out["status"] = "PASS" if not bad else "FAIL"
    lines += [f"FAIL {b}" for b in bad[:60]] + ([f"... {len(bad) - 60} more (all in validity.json)"] if len(bad) > 60 else [])
    lines.append(f"validity (deals {PANEL.start}..{PANEL.stop - 1}, {len(all_cells())} cells): "
                 f"{'PASS' if not bad else 'FAIL (nothing is recorded; keep every file)'}")
    return out, lines


def cmd_validity(a) -> int:
    d = out_dir(a)
    d.mkdir(parents=True, exist_ok=True)
    epath = resolve(a.expected)
    try:
        jobs, files = sc.load_results(a.results)
        edoc, _ = s10.load_doc(epath, EXPECTED_TOOL)
        expected = edoc.get("cells") or {}
        if sorted(expected) != sorted(all_cells()):
            raise Refused(f"{rel(epath)}: cells {sorted(expected)} are not the twelve shop13 cells")
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:   # fail closed: a FAIL JSON replaces any earlier
        reasons = e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]
        out = {"tool": VALIDITY_TOOL, "status": "FAIL", "structure_failures": [f"REFUSED {r}" for r in reasons]}
        (d / "validity.json").write_text(s10.text_json(out))
        write_text(d / "validity.txt", out["structure_failures"] + ["validity: FAIL (nothing checked)"])
        return 1
    out, lines = validity_doc(jobs, files, expected, epath)
    (d / "validity.json").write_text(s10.text_json(out))
    write_text(d / "validity.txt", lines)
    return 0 if out["status"] == "PASS" else 1


def load_validity(path: Path) -> dict:
    """A PASS validity JSON of this tool on the panel; Refused otherwise."""
    if not path.exists():
        raise Refused(f"--validity {rel(path)}: not found")
    V = json.loads(path.read_text())
    if V.get("tool") != VALIDITY_TOOL:
        raise Refused(f"--validity {rel(path)} is not a {VALIDITY_TOOL} JSON")
    bad = []
    if V.get("seeds") != [PANEL.start, PANEL.stop]:
        bad.append(f"validity deals {V.get('seeds')} are not the panel")
    if V.get("status") != "PASS":
        bad.append("validity status is not PASS (nothing is recorded or read out)")
    if sorted(V.get("cells", {})) != sorted(all_cells()):
        bad.append("validity JSON does not hold exactly the twelve cells")
    if bad:
        raise Refused(bad)
    return V


def read_bound(paths: list[str], V: dict | None) -> tuple[list[Path], dict[Path, bytes], list[str]]:
    """Each results file read once; with V, Refused unless they are exactly the files validity hashed."""
    ps = [resolve(x) for x in paths]
    if len({p.resolve() for p in ps}) != len(ps):
        raise Refused(f"a results file is named more than once: {[rel(p) for p in ps]}")
    raw = {p: p.read_bytes() for p in ps}
    hashes = [hashlib.sha256(raw[p]).hexdigest() for p in ps]
    if V is not None and sorted(hashes) != sorted(f["sha256"] for f in V.get("results", [])):
        raise Refused("the --results files are not the ones validity examined (sha256 differ)")
    return ps, raw, hashes


# ------------------------------------------------------------------------------------------------ record
def cmd_record(a) -> int:
    try:
        V = load_validity(resolve(a.validity))
        ps, raw, hashes = read_bound(a.results, V)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        reasons = e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]
        print("\n".join(f"REFUSED {r}" for r in reasons) + "\nrecord: nothing recorded")
        return 1
    import rust_shop_panel as rsp                      # after the guards: a refusal needs no engine
    results, th = [], None
    for p in ps:
        data = json.loads(raw[p])
        t, res = rsp.check_results_for_record(data, str(p), sorted({j["agent"] for j in data["results"]}),
                                              sorted({j["arm"] for j in data["results"]}), len(PANEL), PANEL.start)
        if th is not None and t != th:
            print(f"REFUSED {rel(p)}: thresholds differ between results files\nrecord: nothing recorded")
            return 1
        th = t
        results += res
    _, bad = structure(results)
    if bad:
        print("\n".join(f"REFUSED {r}" for r in bad) + "\nrecord: nothing recorded")
        return 1
    out = rsp.record(results, th, a.entry, out=resolve(a.data_out), ownshop=a.ownshop_name, overwrite=a.overwrite,
                     export_a=True)
    changed = [rel(p) for p, s in zip(ps, hashes) if sha256_file(p) != s]
    if changed:
        print(f"ERROR the results files changed while recording: {changed}")
        return 1
    print(f"recorded {len(results)} cells into {out}; results files unchanged: "
          + ", ".join(f"{rel(p)} {s[:16]}" for p, s in zip(ps, hashes)))
    return 0


# ------------------------------------------------------------------------------------------------ readout: gate
def log_copy(path) -> int:
    """Copy K of a late-start log, from its `shop13l_sK/` path component; Refused when there is none."""
    m = LOG_RE.search(Path(path).as_posix())
    if not m:
        raise Refused(f"--late-logs {path}: no shop13l_sK/ component in the path (the copy is read from it)")
    return int(m.group(1))


def log_stats(raw: bytes, name: str = "log") -> dict:
    """Exposure and late-start counts of one LateStartLayer log (its bytes). total_steps / late_steps sum the last
    `totals` row of each process segment, a segment ending where total_steps drops, exactly as
    late_starts.exposure; Refused when the log has no `totals` row or a line is not JSON."""
    tot = late = seg_t = seg_l = 0
    n_totals, starts, idx, antes, ends, ends_late = 0, 0, [], collections.Counter(), 0, 0
    len_late = len_fresh = 0
    for i, line in enumerate(raw.decode().splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError as e:
            raise Refused(f"{name} line {i}: not JSON ({e})") from None
        ev = r.get("event")
        if ev == "totals":
            n_totals += 1
            if r["total_steps"] < seg_t:                  # a new process (recovery): close the previous segment
                tot, late = tot + seg_t, late + seg_l
            seg_t, seg_l = r["total_steps"], r["late_steps"]
        elif ev == "late_start":
            starts += 1
            idx.append(int(r["bank_index"]))
            antes[int(r["ante"])] += 1
        elif ev == "episode_end":
            ends += 1
            ends_late += int(bool(r.get("late")))
            if r.get("late"):
                len_late += int(r.get("policy_steps") or 0)
            else:
                len_fresh += int(r.get("policy_steps") or 0)
    if not n_totals:
        raise Refused(f"{name}: no totals row (exposure unknown)")
    tot, late = tot + seg_t, late + seg_l
    return {"total_steps": tot, "late_steps": late, "share": late / tot if tot else None, "late_starts": starts,
            "bank_index_min": min(idx) if idx else None, "bank_index_max": max(idx) if idx else None,
            "ante_hist": {str(a): n for a, n in sorted(antes.items())}, "episodes_ended": ends,
            "episodes_ended_late": ends_late,
            "mean_steps_late": len_late / ends_late if ends_late else None,
            "mean_steps_fresh": len_fresh / (ends - ends_late) if ends > ends_late else None}


def load_late_logs(paths: list[str]) -> tuple[dict[int, dict], dict[str, str]]:
    """({K: log_stats} of the three shop13l logs, {path: sha256}); each file read once, the hashed bytes parsed.
    Refused when a copy is missing or named twice."""
    out, shas, bad = {}, {}, []
    for x in paths:
        p = resolve(x)
        k = log_copy(p)
        if k in out:
            bad.append(f"--late-logs: copy {k} named more than once")
            continue
        raw = p.read_bytes()
        shas[rel(p)] = hashlib.sha256(raw).hexdigest()
        out[k] = log_stats(raw, rel(p))
    if miss := [k for k in COPIES if k not in out]:
        bad.append(f"--late-logs: no log for shop13l copies {miss} (the gate needs every copy)")
    if bad:
        raise Refused(bad)
    return out, shas


def gate(stats: dict[int, dict], minimum: float = GATE_MIN) -> dict:
    """Per copy the late share and whether every copy reaches `minimum`; Refused when a copy is missing. A copy with
    no steps (share None) does not meet the gate."""
    if miss := [k for k in COPIES if k not in stats]:
        raise Refused(f"exposure: no log for shop13l copies {miss}")
    share = {k: stats[k]["share"] for k in COPIES}
    return {"min": minimum, "share": {str(k): v for k, v in share.items()},
            "met": all(v is not None and v >= minimum for v in share.values())}


def verdict(lower: float, upper: float, gate_ok: bool) -> str:
    """P's verdict: no verdict below the gate; HELPS lower > 0 (0 is not above 0); HURTS upper < 0; else NMR."""
    if not gate_ok:
        return INADEQUATE
    if lower > 0:
        return HELPS
    if upper < 0:
        return HURTS
    return NMR


# ------------------------------------------------------------------------------------------------ readout: numbers
def blinds_vec(job: dict, deals: list[int]) -> np.ndarray:
    b = {int(r["seed"]): float(r["blinds"]) for r in job["rows"]}
    return np.array([b.get(s, np.nan) for s in deals])


def early_vec(job: dict, deals: list[int], max_ante: int = EARLY_ANTE) -> np.ndarray:
    """Per deal the blinds beaten in Antes 1..max_ante: blind-stream rows with ante <= max_ante, outcome `beaten`."""
    c = collections.Counter(int(r["seed"]) for r in job.get("blinds", [])
                            if int(r["ante"]) <= max_ante and r.get("outcome") == "beaten")
    return np.array([float(c.get(s, 0)) for s in deals])


def late_of(job: dict, deals: list[int], min_ante: int = EARLY_ANTE + 1) -> dict:
    """Blinds beaten from Ante `min_ante` on among the games that reach it: per deal the blind-stream rows with ante >=
    min_ante and outcome `beaten`; a game reaches the ante when it has any blind-stream row there (beaten or lost).
    {"games": count reaching, "mean": mean over them or None when none}."""
    beaten, reached = collections.Counter(), set()
    for r in job.get("blinds", []):
        if int(r["ante"]) >= min_ante:
            s = int(r["seed"])
            reached.add(s)
            beaten[s] += int(r.get("outcome") == "beaten")
    xs = [float(beaten[s]) for s in deals if s in reached]
    return {"games": len(xs), "mean": float(np.mean(xs)) if xs else None}


def late_compare(late: dict[tuple[str, str], list[dict]]) -> dict:
    """Per arm: each run's per-copy {games, mean}, the per-copy difference shop13l - shop13c and its mean over the
    copies that have both means (plain means of different game sets: unpaired, no CI)."""
    out = {}
    for arm in EVAL_ARMS:
        lx, cx = late[("shop13l", arm)], late[("shop13c", arm)]
        d = [None if x["mean"] is None or y["mean"] is None else x["mean"] - y["mean"] for x, y in zip(lx, cx)]
        ok = [v for v in d if v is not None]
        out[arm] = {"shop13l": lx, "shop13c": cx, "d": d, "D": float(np.mean(ok)) if ok else None}
    return out


def compute(v: dict[tuple[str, str], list[np.ndarray]], deals: list[int], g: dict,
            refs: dict[str, list[np.ndarray]] | None = None, early: dict | None = None,
            late: dict | None = None) -> dict:
    """Every statistic from per-(run, arm), per-copy blinds vectors paired by `deals`. `refs`: optional comparator
    vectors per copy ("shop12c+AO"); `early`: per-(run, arm) per-copy Antes 1-4 vectors; `late`: per-(run, arm)
    per-copy `late_of` dicts."""
    out = {"P": {"x": "shop13l+AO", "y": "shop13c+AO", "what": "primary: the late-start arm against the control, arm AO",
                 **s11.contrast(v[("shop13l", "AO")], v[("shop13c", "AO")], deals)},
           "arm_A": {"x": "shop13l", "y": "shop13c", "what": "descriptive: the same difference on arm A",
                     **s11.contrast(v[("shop13l", "A")], v[("shop13c", "A")], deals)}}
    for name, ref in (refs or {}).items():
        out[f"vs_{name}"] = {"x": "shop13l+AO", "y": name, "what": f"descriptive: shop13l+AO against the recorded {name}",
                             **s11.contrast(v[("shop13l", "AO")], ref, deals)}
    out["gate"] = g
    out["verdict"] = verdict(out["P"]["lower"], out["P"]["upper"], g["met"])
    if early is not None:
        e = {}
        for arm in EVAL_ARMS:
            e[arm] = {"mean": {run: [float(x.mean()) for x in early[(run, arm)]] for run in RUNS_NEW},
                      **s11.contrast(early[("shop13l", arm)], early[("shop13c", arm)], deals)}
        out["early"] = e
    if late is not None:
        out["late"] = late_compare(late)
    return out


def r3(x) -> str:
    return "n/a" if x is None else f"{x:.3f}"


def exposure_lines(g: dict, stats: dict[int, dict]) -> list[str]:
    lines = [f"Exposure gate: late_steps / total_steps per shop13l copy {g['share']} (minimum {g['min']}): "
             f"{'MET' if g['met'] else 'NOT MET -> ' + INADEQUATE}"]
    for k in COPIES:
        s = stats[k]
        lines.append(f"   shop13l_s{k}: share {r3(s['share'])} ({s['late_steps']} of {s['total_steps']} steps); late "
                     f"starts {s['late_starts']}, bank index {s['bank_index_min']}..{s['bank_index_max']}, ante "
                     f"histogram {s['ante_hist']}; episodes ended late {s['episodes_ended_late']} / all "
                     f"{s['episodes_ended']}; mean policy steps late {r3(s.get('mean_steps_late'))} / fresh "
                     f"{r3(s.get('mean_steps_fresh'))}")
    return lines


def text(R: dict, stats: dict[int, dict]) -> list[str]:
    lines = exposure_lines(R["gate"], stats)
    for label in ("P", "arm_A", *(x for x in R if x.startswith("vs_"))):
        c = R[label]
        lines.append(f"{label} = {c['x']} minus {c['y']} ({c['what']}), deal-paired, blinds beaten")
        for p in c["copies"]:
            lines.append(f"   copy {p['copy']}: {p['mean_x']:.3f} vs {p['mean_y']:.3f}; d {fmt(p['d'], p['h'])}; better "
                         f"{p['better']} / worse {p['worse']} / same {p['same']}; wins {p['wins_x']} vs {p['wins_y']} "
                         f"(new {p['wins_new']}, lost {p['wins_lost']})")
        lines.append(f"   D (copies-mean per deal, {len(PANEL)} deals): {fmt(c['D'], c['h'])}; half-width {c['h']:.3f}")
    lines.append(f"VERDICT (P, shop13l+AO vs shop13c+AO): {R['verdict']}"
                 + (" (subject to the loophole review)" if R["verdict"] == HELPS else "")
                 + f"; point estimate {R['P']['D']:+.3f}, half-width {R['P']['h']:.3f}")
    lines.append("The intervals are 1.96 x sd / sqrt(300) over deals (normal approximation, logs/shop01c_primary.py): deal "
                 "uncertainty, conditional on these three copies; everything but P is descriptive (no rule).")
    if "early" in R:
        lines.append(f"Antes 1-{EARLY_ANTE} blinds beaten (blind-stream rows with ante <= {EARLY_ANTE}, outcome beaten; "
                     "mean per game, descriptive):")
        for arm, e in R["early"].items():
            lines.append(f"   arm {arm}: shop13l per copy {[round(x, 3) for x in e['mean']['shop13l']]}, shop13c "
                         f"{[round(x, 3) for x in e['mean']['shop13c']]}; shop13l - shop13c D {fmt(e['D'], e['h'])}")
    if "late" in R:
        lines.append(f"Blinds beaten from Ante {EARLY_ANTE + 1} on among games that reach Ante {EARLY_ANTE + 1} "
                     f"(blind-stream rows with ante >= {EARLY_ANTE + 1}, outcome beaten; mean per reaching game, "
                     "games in brackets; plain means, unpaired, no CI):")
        for arm, e in R["late"].items():
            per = {run: ", ".join(f"{r3(x['mean'])} ({x['games']})" for x in e[run]) for run in RUNS_NEW}
            lines.append(f"   arm {arm}: shop13l per copy [{per['shop13l']}], shop13c [{per['shop13c']}]; shop13l - "
                         f"shop13c per copy {[None if x is None else round(x, 3) for x in e['d']]}, mean {r3(e['D'])}")
    lines.append("Diagnostics (counts, no CIs):")
    for n, d in R["diagnostics"].items():
        ms = f"{d['mean_steps']:.0f}" if d["mean_steps"] is not None else "n/a"
        lines.append(f"   {n}: games {d['games']}, wins {d['wins']}, 18+ blinds {d['games_18plus']}, mean steps {ms}, "
                     f"final ante {d['final_ante']}")
        lines.append(f"      AO {d['ao']}, games AO changed {d['ao_games_changed']}")
        lines.append(f"      shop actions {d['shop_actions']}; shop UseConsumable {d['shop_use_consumable']}; hand-phase "
                     f"{d['hand_phase_actions']}; loophole {d['loophole']}")
    return lines


def readout(a, inputs: dict) -> tuple[dict, dict]:
    V = None
    if a.validity:
        V = load_validity(resolve(a.validity))
        inputs[rel(resolve(a.validity))] = sha256_file(resolve(a.validity))
    ps, raw, hashes = read_bound(a.results, V)
    inputs.update({rel(p): s for p, s in zip(ps, hashes)})
    stats, shas = load_late_logs(a.late_logs)
    inputs.update(shas)
    g = gate(stats)
    jobs = [j for p in ps for j in json.loads(raw[p])["results"]]
    cells, bad = structure(jobs)
    if bad:
        raise Refused(bad)
    deals = list(PANEL)
    v = {(run, arm): [] for run in RUNS_NEW for arm in EVAL_ARMS}
    early = {(run, arm): [] for run in RUNS_NEW for arm in EVAL_ARMS}
    late = {(run, arm): [] for run in RUNS_NEW for arm in EVAL_ARMS}
    for k in COPIES:
        for run in RUNS_NEW:
            for arm in EVAL_ARMS:
                n, j = cell(run, k, arm), cells[cell(run, k, arm)]
                bad += s10.coverage(n, [int(r["seed"]) for r in j["rows"]], PANEL)
                b = blinds_vec(j, deals)
                if V is not None:
                    if sc.identity_sha256(j.get("identity")) != V["cells"][n]["identity_sha256"]:
                        bad.append(f"{n}: identity differs from the validated cell's")
                    if any(float(V["cells"][n]["blinds"].get(str(s), "nan")) != x for s, x in zip(deals, b)):
                        bad.append(f"{n}: per-deal blinds differ from the validated cell")
                v[(run, arm)].append(b)
                early[(run, arm)].append(early_vec(j, deals))
                late[(run, arm)].append(late_of(j, deals))
    refs = {}
    if a.shop12_results:
        p12 = resolve(a.shop12_results)
        s12jobs, sha = load_shop12(p12)
        inputs[rel(p12)] = sha
        refs["shop12c+AO"] = []
        for k in COPIES:
            j = s12jobs[k]
            bad += s10.coverage(f"shop12c_s{k}+ov2+shopAO", [int(r["seed"]) for r in j["rows"]], PANEL)
            refs["shop12c+AO"].append(blinds_vec(j, deals))
    if bad:
        raise Refused(bad)
    R = compute(v, deals, g, refs, early, late)
    R["diagnostics"] = {n: s11.diagnostics(cells[n]) for n in all_cells()}
    R["exposure"] = {f"shop13l_s{k}": stats[k] for k in COPIES}
    return R, stats


def cmd_readout(a) -> int:
    d = out_dir(a)
    jp, tp = d / "readout.json", d / "readout.txt"
    if jp.exists() or tp.exists():
        print(f"REFUSED {rel(jp)} or {rel(tp)} exists (a readout is never overwritten)")
        return 1
    inputs: dict[str, str] = {}
    head = ["shop13 readout: late-game training starts (shop13l) against the plain continuation (shop13c), obs v2, "
            f"panel {PANEL.start}-{PANEL.stop - 1}, greedy, arms A and AO"]
    try:
        R, stats = readout(a, inputs)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        lines = [f"REFUSED {r}" for r in e.reasons] if isinstance(e, Refused) else [f"REFUSED unreadable input: {e!r}"]
        print("\n".join(head + lines + ["NO READOUT: refused before computing any contrast"]))
        return 1
    head.append(f"validity {'PASS (' + rel(resolve(a.validity)) + '); results bound by sha256' if a.validity else 'not given: results not bound to a validity run'}")
    head.append("inputs: " + ", ".join(f"{p} {s[:16]}" for p, s in inputs.items()))
    d.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(s11.to_json({"tool": READOUT_TOOL, "inputs": inputs, **R}), indent=1, sort_keys=True) + "\n")
    write_text(tp, head + text(R, stats))
    return 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def refs(s):
        s.add_argument("--shop12-results", default=None, help="shop12's validated panel results.json (pinned; optional; "
                       "on the Mac ~/jru/shop12_run/out/panel/results.json)")

    s = sub.add_parser("verify-pins")
    s.add_argument("--pins", required=True, help="sha256sum lines of the six shop13l/shop13c finals")
    refs(s)
    s = sub.add_parser("expected")
    s.add_argument("--out", required=True)
    s = sub.add_parser("validity")
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--expected", required=True)
    s.add_argument("--out-dir", default=None, help="where validity.json / validity.txt go (default: the first results "
                   "file's folder)")
    s = sub.add_parser("record")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--data-out", required=True)
    s.add_argument("--entry", default=DEFAULT_ENTRY)
    s.add_argument("--ownshop-name", default="+ownshop")
    s.add_argument("--overwrite", action="store_true")
    s = sub.add_parser("readout")
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--late-logs", nargs="+", required=True, help="the three shop13l_sK/late_starts.jsonl (the exposure "
                   "gate; the copy is read from the shop13l_sK/ path component)")
    s.add_argument("--validity", default=None, help="bind the results to a PASS validity.json (recommended)")
    s.add_argument("--out-dir", default=None, help="where readout.json / readout.txt go (default: the first results "
                   "file's folder); never overwritten")
    refs(s)
    a = p.parse_args(argv)
    return {"verify-pins": cmd_verify_pins, "expected": cmd_expected, "validity": cmd_validity, "record": cmd_record,
            "readout": cmd_readout}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
