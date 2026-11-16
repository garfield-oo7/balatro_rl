"""shop12 evaluation side (notes/decisions/rust_port/shop12_plan.md section 4): pins, the twelve expected identities,
validity of the panel, recording from the validated bytes, and the readout (the manipulation gate on held-out teacher
agreement, P with its verdict, the descriptive contrasts and diagnostics). Plays nothing, trains nothing, never calls
git. `verify-pins` and `expected` need the engine (digest, model hashes); `record` needs it to write rows; validity and
readout read JSON only.

    shop12_check.py verify-pins --pins FINALS.sha256 [--shop10-results S10.json] [--shop11-results DIR]
    shop12_check.py expected    --out out/E12.json
    shop12_check.py validity    --results R.json [R2.json ...] --expected out/E12.json [--out-dir DIR]
    shop12_check.py record      --validity DIR/validity.json --results R.json --data-out data/jackdaw_0.2.3
                                [--entry "shop12 LH teacher"] [--ownshop-name +ownshop] [--overwrite]
    shop12_check.py readout     --results R.json --agree AGREE.jsonl [--validity DIR/validity.json]
                                [--shop10-results S10.json] [--shop11-results DIR] [--out-dir DIR]

**Cells.** Agents `shop12t_sK+ov2` (the teacher arm: shop10v_sK continued +1M with LH v2's imitation step) and
`shop12c_sK+ov2` (the control: the same continuation without it), K = 1-3, each on arms A and AO: twelve cells named as
`rust_shop_panel.record` names the rows (`shop12t_s1+ov2`, `shop12t_s1+ov2+shopAO`, ...), from one panel results.json.

**verify-pins (exit 0 / 1).** The six finals `runs/.../{shop12t,shop12c}_sK/final.zip` against --pins (`<sha256>
<path>` lines; a path is matched by its `<run>_sK/final.zip` suffix, absolute or relative; each of the six exactly once,
no other line); `public_view.digest()` equal to shop10's frozen v2 digest. Optional, for the descriptive readouts only:
shop10's results.json against rust_port/shop10/results/results.sha256, and shop11's `DIR/panel_LH2AO/results.json`
against the `panel_LH2AO/results.json` line of rust_port/shop11/results/results.sha256 (`DIR/panel_LH2/results.json`
against its line only when that file exists).

**expected (exit 0 written, 1 refused).** The twelve identities `rust_shop_panel.identity()` gives at the run commit,
each agent's registry path its `<run>_sK/final.zip`; per agent the AO identity without its `ao` block equals the A
identity, neither carries `lh`, and shop12t_sK and shop12c_sK have different model hashes.

**validity (exit 0 PASS, 1 FAIL).** Exactly one job per cell over the --results files; per cell: deals 100000-100299 once
each, masked_taken 0, no dead end, one game_end row per deal and none truncated, AO's step and firing accounting on the
AO arm (`shop11_check.accounting_failures`, keyed on the arm's flags); the identity equal to E12's; within a copy the A
and AO cell of an agent share the model hash, and shop12t's differs from shop12c's. Writes validity.json and
validity.txt into --out-dir (default: the folder of the first results file); the text also goes to stdout.

**record.** Only from a PASS validity of this tool and the results files it hashed (each read once: the hashed bytes are
the recorded bytes): `rust_shop_panel.record` of the twelve cells with arm A exported (+ov2 agents have no plain row),
then a re-hash (unchanged or exit 1).

**readout (exit 0 written, 1 refused).** Plan section 4, blinds beaten, every difference deal-paired:
- Gate (manipulation check): per copy K, target_all(shop12t_sK final) - target_all(shop12c_sK final) >= 0.05, from the
  `lh_teacher.py agree` lines of --agree (a line's copy and run are read from the `<run>_sK/final.zip` suffix of its
  `model`; identical repeated lines are allowed, conflicting ones refused; a copy without both lines is refused). Below
  the gate in any copy: TEACHER NOT LEARNED, no verdict; every number is still printed. kind, play_exact and the
  forced / searched splits are printed for both runs, and shop10v_sK's when its line is present.
- P = shop12t+AO minus shop12c+AO: per copy d with its CI and the copies-mean per deal D with 1.96 x sd (ddof 1) /
  sqrt(300) (logs/shop01c_primary.py, `shop11_check.contrast`). Gate met: HELPS when the lower end > 0 (subject to the
  loophole review), HURTS when the upper end < 0, else NO MEASURED READING.
- Descriptive (no rule): arm A (shop12t - shop12c); shop12t+AO minus shop10v+AO (shop10's recorded cells) and minus
  shop10v+LH2AO (shop11's), when those files are given (each checked against its pin); Antes 1-4 blinds (per deal the
  blind-stream rows with ante <= 4 and outcome `beaten`) per cell and shop12t - shop12c per arm; per cell wins, games at
  18+ blinds, final-ante histogram, mean steps, shop and hand-phase action counts (`shop11_check.diagnostics`).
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
import shop11_check as s11  # noqa: E402  (read-only reuse: accounting, contrast, diagnostics, shop10 loader)

COPIES = (1, 2, 3)
RUNS_NEW = ("shop12t", "shop12c")                     # teacher arm first
EVAL_ARMS = ("A", "AO")
PANEL = range(100_000, 100_300)
EARLY_ANTE = 4
GATE_MIN = 0.05                                       # target_all(shop12t_sK) - target_all(shop12c_sK), every copy
RUNS = s10.RUNS
NOTES = ROOT / "notes" / "decisions" / "rust_port"
SHOP10_PIN = NOTES / "shop10" / "results" / "results.sha256"
SHOP11_PIN = NOTES / "shop11" / "results" / "results.sha256"
EXPECTED_TOOL, VALIDITY_TOOL, READOUT_TOOL = "shop12_check expected", "shop12_check validity", "shop12_check readout"
DEFAULT_ENTRY = "shop12 LH teacher"
HELPS, HURTS, NMR, NOT_LEARNED = "HELPS", "HURTS", "NO MEASURED READING", "TEACHER NOT LEARNED"
AGREE_RE = re.compile(r"(?:^|/)(shop12t|shop12c|shop10v)_s([123])/final\.zip$")
AGREE_KEYS = [f"{m}_{s}" for s in ("all", "forced", "searched") for m in ("n", "target", "kind", "play_exact")]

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


def load_shop11_lh2ao(d: Path) -> tuple[dict[int, dict], str]:
    """({K: shop10v_sK+ov2 LH2AO job} of shop11's LH2AO results.json, its sha256), checked against its pin."""
    doc, sha = load_pinned_json(Path(d) / "panel_LH2AO" / "results.json", SHOP11_PIN, "panel_LH2AO/results.json")
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in doc["results"])
    out, bad = {}, []
    for k in COPIES:
        x = (f"shop10v_s{k}+ov2", "LH2AO")
        if got[x] != 1:
            bad.append(f"shop11 LH2AO results: {got[x]} jobs {x}")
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
    if a.shop10_results:
        try:
            _, sha = s11.load_shop10(resolve(a.shop10_results), SHOP10_PIN)
            seen.append(f"{rel(resolve(a.shop10_results))} sha256 {sha} (pin {rel(SHOP10_PIN)})")
        except (Refused, OSError, ValueError) as e:
            bad += e.reasons if isinstance(e, Refused) else [f"shop10 results unreadable: {e!r}"]
    if a.shop11_results:
        d11 = resolve(a.shop11_results)
        try:
            _, sha = load_shop11_lh2ao(d11)
            seen.append(f"{rel(d11 / 'panel_LH2AO' / 'results.json')} sha256 {sha} (pin {rel(SHOP11_PIN)})")
            lh2 = d11 / "panel_LH2" / "results.json"
            if lh2.exists():
                _, sha2 = load_pinned_json(lh2, SHOP11_PIN, "panel_LH2/results.json")
                seen.append(f"{rel(lh2)} sha256 {sha2} (pin {rel(SHOP11_PIN)})")
        except (Refused, OSError, ValueError) as e:
            bad += e.reasons if isinstance(e, Refused) else [f"shop11 results unreadable: {e!r}"]
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"verify-pins: {'PASS' if not bad else 'FAIL'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ expected
def pair_failures(idents: dict) -> list[str]:
    """Within each copy: each agent's AO identity without `ao` equals its A identity (so the model hash too), neither
    carries `lh`, A has no `ao`; shop12t's model hash differs from shop12c's. `idents` maps cell name to identity."""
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
                bad.append(f"{n}: an identity carries an lh block (shop12 plays no LH arm)")
            if canonical(strip_ao(io)) != canonical(ia):
                bad.append(f"{n}: the AO identity without ao differs from A's in {sc.differing_keys(strip_ao(io), ia)}")
            h[run] = ia.get("model_sha256")
        if h["shop12t"] and h["shop12t"] == h["shop12c"]:
            bad.append(f"copy {k}: shop12t and shop12c have the same model hash {h['shop12t'][:16]}")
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
        bad.append(f"unexpected jobs (only shop12t/shop12c_s1-3+ov2, arms A and AO): {extra}")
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
            raise Refused(f"{rel(epath)}: cells {sorted(expected)} are not the twelve shop12 cells")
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
def load_agree(path: Path) -> dict[tuple[str, int], dict]:
    """{(run, K): agreement line} of an `lh_teacher.py agree` JSONL; lines of other models are ignored; identical
    repeats allowed, conflicting repeats Refused."""
    out, bad = {}, []
    for i, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError as e:
            raise Refused(f"--agree line {i}: not JSON ({e})") from None
        m = AGREE_RE.search(str(d.get("model", "")))
        if not m:
            continue
        key = (m.group(1), int(m.group(2)))
        if key in out and canonical({k: v for k, v in out[key].items() if k != "model"}) != \
                canonical({k: v for k, v in d.items() if k != "model"}):
            bad.append(f"--agree: conflicting lines for {key[0]}_s{key[1]} (line {i})")
        out[key] = d
    if bad:
        raise Refused(bad)
    return out


def gate_diff(t, c) -> float | None:
    """target_all difference rounded to 9 places (the inputs carry 4: 0.35 - 0.30 must count as 0.05)."""
    if t is None or c is None:
        return None
    return round(float(t) - float(c), 9)


def gate(agree: dict[tuple[str, int], dict], minimum: float = GATE_MIN) -> dict:
    """Per copy the target_all difference shop12t - shop12c and whether every copy reaches `minimum`. Refused when a
    copy lacks either line or its target_all."""
    miss = [f"{run}_s{k}" for k in COPIES for run in RUNS_NEW
            if (run, k) not in agree or agree[(run, k)].get("target_all") is None]
    if miss:
        raise Refused(f"--agree: no target_all for {miss} (the gate needs both runs in every copy)")
    diffs = {k: gate_diff(agree[("shop12t", k)]["target_all"], agree[("shop12c", k)]["target_all"]) for k in COPIES}
    return {"min": minimum, "diff": {str(k): v for k, v in diffs.items()},
            "met": all(v >= minimum for v in diffs.values())}


def verdict(lower: float, upper: float, gate_ok: bool) -> str:
    """P's verdict: no verdict below the gate; HELPS lower > 0 (0 is not above 0); HURTS upper < 0; else NMR."""
    if not gate_ok:
        return NOT_LEARNED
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


def compute(v: dict[tuple[str, str], list[np.ndarray]], deals: list[int], g: dict,
            refs: dict[str, list[np.ndarray]] | None = None, early: dict | None = None) -> dict:
    """Every statistic from per-(run, arm), per-copy blinds vectors paired by `deals`. `refs`: optional comparator
    vectors per copy ("shop10v+AO", "shop10v+LH2AO"); `early`: per-(run, arm) per-copy Antes 1-4 vectors."""
    out = {"P": {"x": "shop12t+AO", "y": "shop12c+AO", "what": "primary: the teacher arm against the control, arm AO",
                 **s11.contrast(v[("shop12t", "AO")], v[("shop12c", "AO")], deals)},
           "arm_A": {"x": "shop12t", "y": "shop12c", "what": "descriptive: the same difference on arm A",
                     **s11.contrast(v[("shop12t", "A")], v[("shop12c", "A")], deals)}}
    for name, ref in (refs or {}).items():
        out[f"vs_{name}"] = {"x": "shop12t+AO", "y": name, "what": f"descriptive: shop12t+AO against the recorded {name}",
                             **s11.contrast(v[("shop12t", "AO")], ref, deals)}
    out["gate"] = g
    out["verdict"] = verdict(out["P"]["lower"], out["P"]["upper"], g["met"])
    if early is not None:
        e = {}
        for arm in EVAL_ARMS:
            e[arm] = {"mean": {run: [float(x.mean()) for x in early[(run, arm)]] for run in RUNS_NEW},
                      **s11.contrast(early[("shop12t", arm)], early[("shop12c", arm)], deals)}
        out["early"] = e
    return out


def agree_lines(agree: dict) -> list[str]:
    lines = []
    for k in COPIES:
        for run in ("shop12t", "shop12c", "shop10v"):
            d = agree.get((run, k))
            if d is None:
                if run != "shop10v":
                    lines.append(f"   {run}_s{k}: no line")
                continue
            lines.append(f"   {run}_s{k}: " + ", ".join(f"{key} {d.get(key)}" for key in AGREE_KEYS))
    return lines


def text(R: dict, agree: dict) -> list[str]:
    g = R["gate"]
    lines = [f"Manipulation gate: target_all(shop12t_sK) - target_all(shop12c_sK) per copy {g['diff']} (minimum "
             f"{g['min']}): {'MET' if g['met'] else 'NOT MET -> ' + NOT_LEARNED}",
             "Held-out agreement with LH (lh_teacher.py agree; never a verdict):"] + agree_lines(agree)
    for label in ("P", "arm_A", *(x for x in R if x.startswith("vs_"))):
        c = R[label]
        lines.append(f"{label} = {c['x']} minus {c['y']} ({c['what']}), deal-paired, blinds beaten")
        for p in c["copies"]:
            lines.append(f"   copy {p['copy']}: {p['mean_x']:.3f} vs {p['mean_y']:.3f}; d {fmt(p['d'], p['h'])}; better "
                         f"{p['better']} / worse {p['worse']} / same {p['same']}; wins {p['wins_x']} vs {p['wins_y']} "
                         f"(new {p['wins_new']}, lost {p['wins_lost']})")
        lines.append(f"   D (copies-mean per deal, {len(PANEL)} deals): {fmt(c['D'], c['h'])}; half-width {c['h']:.3f}")
    lines.append(f"VERDICT (P, shop12t+AO vs shop12c+AO): {R['verdict']}"
                 + (" (subject to the loophole review)" if R["verdict"] == HELPS else "")
                 + f"; point estimate {R['P']['D']:+.3f}, half-width {R['P']['h']:.3f}")
    lines.append("The intervals are 1.96 x sd / sqrt(300) over deals (normal approximation, logs/shop01c_primary.py): deal "
                 "uncertainty, conditional on these three copies; everything but P is descriptive (no rule).")
    if "early" in R:
        lines.append(f"Antes 1-{EARLY_ANTE} blinds beaten (blind-stream rows with ante <= {EARLY_ANTE}, outcome beaten; "
                     "mean per game, descriptive):")
        for arm, e in R["early"].items():
            lines.append(f"   arm {arm}: shop12t per copy {[round(x, 3) for x in e['mean']['shop12t']]}, shop12c "
                         f"{[round(x, 3) for x in e['mean']['shop12c']]}; shop12t - shop12c D {fmt(e['D'], e['h'])}")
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
    apath = resolve(a.agree)
    inputs[rel(apath)] = sha256_file(apath)
    agree = load_agree(apath)
    g = gate(agree)
    jobs = [j for p in ps for j in json.loads(raw[p])["results"]]
    cells, bad = structure(jobs)
    if bad:
        raise Refused(bad)
    deals = list(PANEL)
    v = {(run, arm): [] for run in RUNS_NEW for arm in EVAL_ARMS}
    early = {(run, arm): [] for run in RUNS_NEW for arm in EVAL_ARMS}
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
    refs = {}
    if a.shop10_results:
        p10 = resolve(a.shop10_results)
        shop10, sha = s11.load_shop10(p10, SHOP10_PIN)
        inputs[rel(p10)] = sha
        refs["shop10v+AO"] = []
        for k in COPIES:
            j = shop10[(f"shop10v_s{k}+ov2", "AO")]
            bad += s10.coverage(f"shop10v_s{k}+ov2+shopAO", [int(r["seed"]) for r in j["rows"]], PANEL)
            refs["shop10v+AO"].append(blinds_vec(j, deals))
    if a.shop11_results:
        d11 = resolve(a.shop11_results)
        lh, sha = load_shop11_lh2ao(d11)
        inputs[rel(d11 / "panel_LH2AO" / "results.json")] = sha
        refs["shop10v+LH2AO"] = []
        for k in COPIES:
            bad += s10.coverage(f"shop10v_s{k}+ov2+shopLH2AO", [int(r["seed"]) for r in lh[k]["rows"]], PANEL)
            refs["shop10v+LH2AO"].append(blinds_vec(lh[k], deals))
    if bad:
        raise Refused(bad)
    R = compute(v, deals, g, refs, early)
    R["diagnostics"] = {n: s11.diagnostics(cells[n]) for n in all_cells()}
    R["agreement"] = {f"{run}_s{k}": d for (run, k), d in sorted(agree.items())}
    return R, agree


def cmd_readout(a) -> int:
    d = out_dir(a)
    jp, tp = d / "readout.json", d / "readout.txt"
    if jp.exists() or tp.exists():
        print(f"REFUSED {rel(jp)} or {rel(tp)} exists (a readout is never overwritten)")
        return 1
    inputs: dict[str, str] = {}
    head = ["shop12 readout: LH v2 teacher (shop12t) against the plain continuation (shop12c), obs v2, panel "
            f"{PANEL.start}-{PANEL.stop - 1}, greedy, arms A and AO"]
    try:
        R, agree = readout(a, inputs)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        lines = [f"REFUSED {r}" for r in e.reasons] if isinstance(e, Refused) else [f"REFUSED unreadable input: {e!r}"]
        print("\n".join(head + lines + ["NO READOUT: refused before computing any contrast"]))
        return 1
    head.append(f"validity {'PASS (' + rel(resolve(a.validity)) + '); results bound by sha256' if a.validity else 'not given: results not bound to a validity run'}")
    head.append("inputs: " + ", ".join(f"{p} {s[:16]}" for p, s in inputs.items()))
    d.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(s11.to_json({"tool": READOUT_TOOL, "inputs": inputs, **R}), indent=1, sort_keys=True) + "\n")
    write_text(tp, head + text(R, agree))
    return 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def refs(s):
        s.add_argument("--shop10-results", default=None, help="shop10's validated results.json (pinned; optional)")
        s.add_argument("--shop11-results", default=None, help="folder holding shop11's panel_LH2AO/results.json "
                       "(pinned; optional)")

    s = sub.add_parser("verify-pins")
    s.add_argument("--pins", required=True, help="sha256sum lines of the six shop12t/shop12c finals")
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
    s.add_argument("--agree", required=True, help="lh_teacher.py agree JSONL (the manipulation gate)")
    s.add_argument("--validity", default=None, help="bind the results to a PASS validity.json (recommended)")
    s.add_argument("--out-dir", default=None, help="where readout.json / readout.txt go (default: the first results "
                   "file's folder); never overwritten")
    refs(s)
    a = p.parse_args(argv)
    return {"verify-pins": cmd_verify_pins, "expected": cmd_expected, "validity": cmd_validity, "record": cmd_record,
            "readout": cmd_readout}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
