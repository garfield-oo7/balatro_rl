"""shop18 evaluation side (notes/decisions/rust_port/shop18_plan.md sections 3-8, AM1 in section 9; owner_questions.md
Round 19): teacher v2 (shop18t) against the plain continuation (shop18c) and a second plain continuation (shop18d,
seed K+10), all from the shop13c finals. Pins, the expected identities, validity per block, the manipulation gate on
the held-out shadow labels, recording, the readout and the decision. Plays nothing, trains nothing, never calls git.
`verify-pins`, `expected` and `gate` need the engine / torch; `record` needs it to write rows; `readout` imports
rust_scripted_shop for the diagnostics; `decide` reads JSON only. Built on shop09/10/11/14/15/16_check.

    shop18_check.py verify-pins --pins out/finals.sha256
    shop18_check.py expected    --out out/E18.json
    shop18_check.py validity    --block fresh|panel --results R.json --expected out/E18.json --json-out V.json
    shop18_check.py gate        --labels-root runs/shop18_labels --json-out out/gate.json
    shop18_check.py record      --block fresh|panel --validity V.json --results R.json --data-out DIR [--entry E]
    shop18_check.py readout     --fresh-validity VF.json --fresh-results RF.json --panel-validity VP.json
                                --panel-results RP.json --gate out/gate.json --out out/readout.json
    shop18_check.py decide      --readout out/readout.json --loophole clean|pending

**Cells and blocks.** Agents `<run>_sK+ov2`, run in shop18t, shop18c, shop18d, K = 1-3. Two blocks, validated and
recorded apart, never pooled: the fresh block 920000-921999 (2,000 deals, arm AO only: nine cells; the primary) and the
panel 100000-100299 (arms A and AO: eighteen cells; descriptive).

**expected.** The eighteen identities `rust_shop_panel.identity()` gives (nine agents x A, AO); each agent's registry path
is its `<run>_sK/final.zip`; per agent the AO identity without `ao` equals the A identity, neither carries `lh`; within a
copy the three runs have three different model hashes. The fresh block's cells use the AO identities.

**validity.** Exactly one job per cell of the block; per cell the block's deals once each, masked_taken 0, no dead end,
one game_end row per deal, none truncated (`shop14_check.basic_failures`); AO accounting (`shop11_check
.accounting_failures`); identity equal to E18's; per copy the three runs' model hashes differ, and on the panel A and AO
of an agent share one. PASS or INVALID RUN.

**gate (plan section 4 with AM1).** Per copy K, on the held-out (deal % 10 == 9) AOS labels of copy K
(`runs/shop18_labels/sK`): greedy agreement of shop18t, shop18c and shop18d (`lh_teacher.agreement`, v2 components).
Gate: in every copy, exact-discard agreement on v2-eligible discards shop18t - shop18c >= G = 0.05; else TEACHER NOT
LEARNED. Descriptive (AM1): play-or-discard agreement on LH-play labels (all, forced, searched), the other components,
and for shop18t and shop18c on eligible discards where the model discards: exact rate, beside the rate a "take the
top-ratio slot" rule would score on the same labels (and how often the model's discard is the top-ratio slot).

**record.** Only from a PASS validity of the block, from the validated bytes. Fresh: the nine AO cells into a data folder
that is not the panel's (default data/shop18_fresh920000/). Panel: the eighteen cells with arm A exported (+ov2 agents).

**readout (plan section 4).** P = shop18t+AO minus shop18c+AO on the fresh block, deal-paired copies-mean, z 1.96 (k = 1),
`shop15_check.contrast`. Verdict: TEACHER NOT LEARNED when the gate fails; HELPS when lower > 0 and all three per-copy
differences > 0 (subject to the loophole review); HURTS when upper < 0; else NO MEASURED READING. Route (section 8 item
1): TEACHER NOT LEARNED -> Round 20 (money); upper < +0.15 -> teaching of this form set aside, Round 20, whatever the
verdict; HELPS -> shop18t is the base, the teacher is extended; otherwise another teacher round only with a new reason.
Descriptive: shop18d - shop18c and shop18t - shop18d on the fresh block; the across-copy spread of the per-copy P; the
panel (A and AO: t - c, d - c); Antes 1-4 and from-Ante-5 blinds; wins; the Obelisk tracking line (shop16_check's code)
on the fresh AO cells; shop11_check's diagnostics.

**decide.** From the readout and the loophole review (a person's reading, `clean` or `pending`): the final verdict and
the route.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop09_check as sc  # noqa: E402
import shop10_check as s10  # noqa: E402
import shop11_check as s11  # noqa: E402
import shop14_check as s14  # noqa: E402
import shop15_check as s15  # noqa: E402
import shop16_check as s16  # noqa: E402

COPIES = (1, 2, 3)
TEACHER, CONTROL, SECOND = "shop18t", "shop18c", "shop18d"
RUNS_NEW = (TEACHER, CONTROL, SECOND)
PANEL = range(100_000, 100_300)
FRESH = range(920_000, 922_000)
BLOCKS = {"fresh": FRESH, "panel": PANEL}
BLOCK_ARMS = {"fresh": ("AO",), "panel": ("A", "AO")}
GATE_G = 0.05                                       # AM1: min(0.05, half the smallest probe gain) = 0.05
MEANINGFUL = 0.15                                   # Round 19 Q8
Z95 = 1.96
RUNS = s10.RUNS
PANEL_DATA = ROOT / "data" / "jackdaw_0.2.3"
DEFAULT_FRESH_DATA = ROOT / "data" / "shop18_fresh920000"
EXPECTED_TOOL, VALIDITY_TOOL, GATE_TOOL, READOUT_TOOL = ("shop18_check expected", "shop18_check validity",
                                                        "shop18_check gate", "shop18_check readout")
DEFAULT_ENTRY = {"fresh": "shop18 teacher v2, fresh 920000-921999 (AO)", "panel": "shop18 teacher v2, panel (A, AO)"}
HELPS, HURTS, NMR, TNL = "HELPS", "HURTS", "NO MEASURED READING", "TEACHER NOT LEARNED"
ROUTE_MONEY_TNL = "Round 20: late-game money (teacher not learned)"
ROUTE_SET_ASIDE = "teaching of this form set aside; Round 20: late-game money (upper end below +0.15)"
ROUTE_BASE = "shop18t becomes the base; the next pass extends the teacher (DAgger round 2 or more labels)"
ROUTE_NEW_REASON = "another teacher round only with a new reason"
ROUTE_PENDING = "HELPS pending the loophole review: no route until it is clean"

Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt


# ------------------------------------------------------------------------------------------------ names
def agent(run: str, k: int) -> str:
    return f"{run}_s{k}+ov2"


def cell(run: str, k: int, arm: str) -> str:
    return sc.cell_name(agent(run, k), arm)


def block_of(name: str) -> range:
    if name not in BLOCKS:
        raise Refused(f"--block {name}: only fresh ({FRESH.start}..{FRESH.stop - 1}) or panel")
    return BLOCKS[name]


def all_cells(block: str) -> list[str]:
    return [cell(run, k, arm) for k in COPIES for run in RUNS_NEW for arm in BLOCK_ARMS[block]]


def model_path(run: str, k: int) -> str:
    return f"{RUNS}/{run}_s{k}/final.zip"


def strip_ao(ident) -> dict:
    return {k: v for k, v in (ident or {}).items() if k != "ao"}


# ------------------------------------------------------------------------------------------------ pins
def cmd_verify_pins(a) -> int:
    bad, seen = [], []
    want = {f"{run}_s{k}/final.zip": model_path(run, k) for run in RUNS_NEW for k in COPIES}
    used = collections.Counter()
    for line in resolve(a.pins).read_text().splitlines():
        if not line.strip():
            continue
        sha, p = line.split()[0], line.split()[-1]
        key = next((w for w in want if p in (w, want[w]) or p.endswith("/" + w)), None)
        if key is None:
            bad.append(f"unexpected pin line for {p}")
            continue
        used[key] += 1
        f = resolve(want[key])
        got = sha256_file(f) if f.exists() else None
        seen.append(f"{want[key]} sha256 {got} (pin {sha})")
        if got != sha:
            bad.append(f"{want[key]}: sha256 {str(got)[:16]} is not the pinned {sha[:16]}")
    bad += [f"{w}: {used[w]} pin lines (need exactly one)" for w in want if used[w] != 1]
    try:
        import public_view as pv
        d = pv.digest()
        seen.append(f"public_view.digest() {d}")
        if d != s10.V2_DIGEST:
            bad.append(f"public_view.digest() {d[:16]} is not shop10's frozen {s10.V2_DIGEST[:16]}")
    except ImportError as e:
        bad.append(f"public_view not importable: {e!r}")
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"verify-pins: {'PASS' if not bad else 'FAIL'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ expected
def pair_failures(idents: dict, block: str = "panel") -> list[str]:
    """Per copy: the three runs' model hashes differ; on the panel each agent's AO identity without `ao` equals its A
    identity and only AO carries `ao`; no identity carries `lh`. `idents` maps cell name to identity."""
    bad = []
    for k in COPIES:
        h = {}
        for run in RUNS_NEW:
            n = agent(run, k)
            io = idents.get(cell(run, k, "AO")) or {}
            if "lh" in io or "ao" not in io:
                bad.append(f"{n}: the AO identity must carry ao and no lh")
            if "A" in BLOCK_ARMS[block]:
                ia = idents.get(cell(run, k, "A")) or {}
                if ia.get("model_sha256") != io.get("model_sha256") or not ia.get("model_sha256"):
                    bad.append(f"{n}: arms A and AO do not share one model hash")
                if "ao" in ia or "lh" in ia:
                    bad.append(f"{n}: the A identity carries ao or lh")
                if canonical(strip_ao(io)) != canonical(ia):
                    bad.append(f"{n}: the AO identity without ao differs from A's in {sc.differing_keys(strip_ao(io), ia)}")
            h[run] = io.get("model_sha256")
        if len({x for x in h.values() if x}) != len(RUNS_NEW):
            bad.append(f"copy {k}: the three runs do not have three different model hashes {h}")
    return bad


def cmd_expected(a) -> int:
    import rust_shop_panel as rsp
    cells = {}
    for run in RUNS_NEW:
        for k in COPIES:
            path, flags = rsp.agent_row(agent(run, k))
            if path != model_path(run, k):
                print(f"REFUSED {agent(run, k)}: registry model {path} is not {model_path(run, k)}\nexpected: nothing written")
                return 1
            for arm in BLOCK_ARMS["panel"]:
                cells[cell(run, k, arm)] = rsp.identity(path, flags, arm)
    bad = pair_failures(cells, "panel")
    if bad:
        print("\n".join(f"REFUSED {b}" for b in bad) + "\nexpected: nothing written")
        return 1
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json({"tool": EXPECTED_TOOL, "cells": cells}))
    print(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)}); {len(cells)} cells")
    return 0


# ------------------------------------------------------------------------------------------------ validity
def structure(jobs: list[dict], block: str) -> tuple[dict[str, dict], list[str]]:
    want = {(agent(run, k), arm) for run in RUNS_NEW for k in COPIES for arm in BLOCK_ARMS[block]}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if dup := sorted(x for x, n in got.items() if n > 1):
        bad.append(f"duplicate jobs: {dup}")
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs (only shop18t/c/d_s1-3+ov2, arms {' '.join(BLOCK_ARMS[block])}): {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs: {missing}")
    if bad:
        return {}, bad
    return {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}, []


def validity_doc(jobs: list[dict], block: str, expected: dict, out: dict) -> tuple[dict, list[str]]:
    deals = block_of(block)
    cells, bad = structure(jobs, block)
    out["structure_failures"] = list(bad)
    lines = []
    for n in all_cells(block) if cells else ():
        job = cells[n]
        ident = job.get("identity")
        try:
            b = s14.basic_failures(n, job, deals) + s11.accounting_failures(n, job, deals)
        except (KeyError, TypeError, ValueError) as e:
            b = [f"{n}: malformed job, a field the checks read is missing or wrong ({e!r})"]
        b += sc.identity_mismatch(n, ident, expected.get(n))
        rows = job.get("rows", [])
        out["cells"][n] = {"agent": job["agent"], "arm": job["arm"], "valid": not b, "failures": b, "games": len(rows),
                           "model_sha256": (ident or {}).get("model_sha256"), "identity_sha256": sc.identity_sha256(ident),
                           "blinds": {str(int(r["seed"])): r["blinds"] for r in rows}}
        lines.append(f"{n}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(rows)}, masked "
                     f"{sum(int(r.get('masked_taken', 0)) for r in rows)}, dead ends {sum(int(r.get('dead_end', 0)) for r in rows)}, "
                     f"truncated {sum(1 for g in job.get('game_end', []) if g.get('outcome') == 'truncated')}")
        bad += b
    if cells:
        pb = pair_failures({n: j.get("identity") for n, j in cells.items()}, block)
        out["pair_failures"] = pb
        bad += pb
    out["status"] = "PASS" if not bad else "INVALID RUN"
    lines += [f"FAIL {b}" for b in bad[:60]] + ([f"... {len(bad) - 60} more (all in --json-out)"] if len(bad) > 60 else [])
    lines.append(f"validity ({block} deals {deals.start}..{deals.stop - 1}, {len(all_cells(block))} cells): "
                 f"{'PASS' if not bad else 'FAIL (INVALID RUN: nothing is recorded; keep every file)'}")
    return out, lines


def cmd_validity(a) -> int:
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    epath = resolve(a.expected)
    out = {"tool": VALIDITY_TOOL, "block": a.block, "seeds": None, "results": [], "structure_failures": [],
           "expected": {"path": rel(epath), "sha256": sha256_file(epath) if epath.exists() else None},
           "cells": {}, "status": "INVALID RUN"}
    try:
        deals = block_of(a.block)
        out["seeds"] = [deals.start, deals.stop]
        jobs, files = sc.load_results(a.results)
        out["results"] = files
        edoc, _ = s10.load_doc(epath, EXPECTED_TOOL)
        expected = edoc.get("cells") or {}
        if sorted(expected) != sorted(all_cells("panel")):
            raise Refused(f"{rel(epath)}: cells are not the eighteen shop18 cells")
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        out["structure_failures"] = [f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)])]
        p.write_text(s10.text_json(out))
        print("\n".join(out["structure_failures"]) + "\nvalidity: FAIL (nothing checked)")
        return 1
    V, lines = validity_doc(jobs, a.block, expected, out)
    p.write_text(s10.text_json(V))
    print("\n".join(lines))
    return 0 if V["status"] == "PASS" else 1


def load_validity(path: Path, block: str) -> dict:
    if not path.exists():
        raise Refused(f"--validity {rel(path)}: not found")
    V = json.loads(path.read_text())
    deals = block_of(block)
    bad = []
    if V.get("tool") != VALIDITY_TOOL:
        bad.append(f"--validity {rel(path)} is not a {VALIDITY_TOOL} JSON")
    if V.get("block") != block or V.get("seeds") != [deals.start, deals.stop]:
        bad.append(f"validity block {V.get('block')} {V.get('seeds')} is not {block} {deals.start}..{deals.stop - 1}")
    if V.get("status") != "PASS":
        bad.append("validity status is not PASS (nothing is recorded or read out)")
    if sorted(V.get("cells", {})) != sorted(all_cells(block)):
        bad.append(f"validity JSON does not hold exactly the {block} cells")
    if bad:
        raise Refused(bad)
    return V


# ------------------------------------------------------------------------------------------------ gate
def gate_rule(t_exact: dict, c_exact: dict, g: float = GATE_G) -> dict:
    """AM1: per copy shop18t - shop18c exact-discard agreement (v2-eligible held-out discards) >= g; met when every copy
    passes. A copy missing or None does not pass. The rates are rounded to 4 decimals (lh_teacher), so the difference
    is rounded to 10 decimals before the comparison: an exact +0.05 passes despite binary floating point."""
    diff = {}
    for k in COPIES:
        t, c = t_exact.get(k), c_exact.get(k)
        diff[k] = None if t is None or c is None else round(float(t) - float(c), 10)
    ok = {k: d is not None and d >= g for k, d in diff.items()}
    return {"G": g, "diff": {str(k): d for k, d in diff.items()}, "pass": {str(k): v for k, v in ok.items()},
            "met": all(ok.values())}


def discard_detail(g: np.ndarray, data: dict) -> dict:
    """On v2-eligible LH discards where the model discards: exact rate; the rate a "take the top-ratio slot" rule would
    score there (LH's slot has the highest ratio among legal discards, ties allowed); how often the model's discard is
    a top-ratio slot. Counts as [numerator, denominator]."""
    import lh_teacher as lt
    rows = np.arange(data["n"])
    lab, types = data["label"], data["types"]
    elig = (types[rows, lab] == lt.DISCARD) & data["exact"]
    chose = types[rows, g] == lt.DISCARD
    sel = np.where(elig & chose)[0]
    ratio = data["obs"]["menu_discard_ratio"]
    legal = data["mask"] & (types == lt.DISCARD)
    top_rule = top_model = 0
    for i in sel:
        r = np.where(legal[i], ratio[i], -np.inf)
        top_rule += int(r[lab[i]] >= r.max())
        top_model += int(r[g[i]] >= r.max())
    n = len(sel)
    return {"exact_when_discarding": [int((g[sel] == lab[sel]).sum()), n], "top_ratio_rule": [top_rule, n],
            "model_discard_is_top_ratio": [top_model, n], "chose_discard_on_eligible": [n, int(elig.sum())]}


def kind_split(g: np.ndarray, data: dict) -> dict:
    """Play-or-discard agreement on LH-play labels: all, forced, searched ([numerator, denominator])."""
    import lh_teacher as lt
    rows = np.arange(data["n"])
    want, got = data["types"][rows, data["label"]], data["types"][rows, g]
    play = want == lt.PLAY
    out = {}
    for name, sel in (("all", play), ("forced", play & (data["kind"] == "forced")), ("searched", play & (data["kind"] == "searched"))):
        out[name] = [int((got[sel] == want[sel]).sum()), int(sel.sum())]
    return out


def cmd_gate(a) -> int:
    import lh_teacher as lt
    from sb3_contrib import MaskablePPO
    out = {"tool": GATE_TOOL, "G": GATE_G, "labels_root": a.labels_root, "copies": {}}
    for k in COPIES:
        d = str(Path(a.labels_root) / f"s{k}")
        held = lt.load_labels([d], heldout=True)
        if not held["n"]:
            print(f"REFUSED copy {k}: no held-out labels in {d}")
            return 1
        rec = json.loads((Path(d) / "recording.json").read_text())
        if rec.get("arm") != "AOS" or rec.get("agent") != f"shop13c_s{k}+ov2":
            print(f"REFUSED copy {k}: {d} was recorded by {rec.get('agent')} arm {rec.get('arm')} (want shop13c_s{k}+ov2 AOS)")
            return 1
        c = {"labels": d, "labels_digest": lt.labels_digest([d]), "n_heldout": held["n"], "models": {}}
        for run in RUNS_NEW:
            mp = ROOT / model_path(run, k)
            m = MaskablePPO.load(str(mp), device="cpu")
            m.policy.set_training_mode(False)
            g = lt.greedy_actions(m.policy, held)
            c["models"][run] = {"model": model_path(run, k), "sha256": sha256_file(mp),
                                "agreement": lt.agreement(m.policy, held), "kind_on_lh_play": kind_split(g, held),
                                "discard_detail": discard_detail(g, held)}
        out["copies"][str(k)] = c
    ex = {run: {k: out["copies"][str(k)]["models"][run]["agreement"]["v2"]["discard_exact_eligible"] for k in COPIES}
          for run in RUNS_NEW}
    out["rule"] = gate_rule(ex[TEACHER], ex[CONTROL])
    out["exact_discard_eligible"] = {run: {str(k): v for k, v in x.items()} for run, x in ex.items()}
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print("\n".join(gate_lines(out)))
    return 0


def gate_lines(G: dict) -> list[str]:
    r = G["rule"]
    lines = [f"Gate (AM1): exact-discard agreement on v2-eligible held-out AOS labels, shop18t - shop18c >= {r['G']} in "
             f"every copy: {'MET' if r['met'] else 'NOT MET -> ' + TNL}"]
    for k in COPIES:
        c = G["copies"][str(k)]
        d = r["diff"][str(k)]
        lines.append(f"   copy {k} (held-out labels {c['n_heldout']}): diff {'n/a' if d is None else f'{d:+.4f}'} "
                     f"({'pass' if r['pass'][str(k)] else 'FAIL'})")
        for run in RUNS_NEW:
            m = c["models"][run]
            v2 = m["agreement"]["v2"]
            dd = m["discard_detail"]
            lines.append(f"      {run}: exact discard {v2['discard_exact_eligible']} (n {v2['n_discard_exact_eligible']}); "
                         f"exact play scored {v2['play_exact_scored']} (n {v2['n_play_exact_scored']}); play-or-discard "
                         f"on LH plays {m['kind_on_lh_play']} (descriptive, AM1); on LH discards {v2['kind_on_lh_discard']}; "
                         f"exact when discarding {dd['exact_when_discarding']} vs top-ratio rule {dd['top_ratio_rule']}, "
                         f"model discard top-ratio {dd['model_discard_is_top_ratio']}")
    return lines


def load_gate(path: Path) -> dict:
    G = json.loads(Path(path).read_text())
    if G.get("tool") != GATE_TOOL:
        raise Refused(f"--gate {rel(path)} is not a {GATE_TOOL} JSON")
    ex = G["exact_discard_eligible"]
    rule = gate_rule({k: ex[TEACHER].get(str(k)) for k in COPIES}, {k: ex[CONTROL].get(str(k)) for k in COPIES})
    if rule["met"] != G["rule"]["met"]:
        raise Refused("--gate: its recorded rule does not follow from its numbers")
    return G


# ------------------------------------------------------------------------------------------------ record
def record_plan(block: str, data_out: Path) -> dict:
    """{arms, export_a} of a block's recording; Refused for a fresh recording into the panel's data folder."""
    block_of(block)
    if block == "fresh":
        if Path(data_out).resolve() == PANEL_DATA.resolve():
            raise Refused(f"--data-out {rel(data_out)} is the panel's data folder; the fresh block is recorded apart")
        return {"arms": ("AO",), "export_a": False}
    return {"arms": ("A", "AO"), "export_a": True}


def cmd_record(a) -> int:
    try:
        deals = block_of(a.block)
        plan = record_plan(a.block, resolve(a.data_out))
        V = load_validity(resolve(a.validity), a.block)
        ps, raw, hashes = s11.read_bound(a.results, V)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]))
              + "\nrecord: nothing recorded")
        return 1
    import rust_shop_panel as rsp
    results, th = [], None
    for p in ps:
        data = json.loads(raw[p])
        t, res = rsp.check_results_for_record(data, str(p), sorted({j["agent"] for j in data["results"]}),
                                              sorted({j["arm"] for j in data["results"]}), len(deals), deals.start)
        if th is not None and t != th:
            print(f"REFUSED {rel(p)}: thresholds differ between results files\nrecord: nothing recorded")
            return 1
        th = t
        results += res
    _, bad = structure(results, a.block)
    if bad:
        print("\n".join(f"REFUSED {r}" for r in bad) + "\nrecord: nothing recorded")
        return 1
    out = rsp.record(results, th, a.entry or DEFAULT_ENTRY[a.block], out=resolve(a.data_out), export_a=plan["export_a"])
    changed = [rel(p) for p, s in zip(ps, hashes) if sha256_file(p) != s]
    if changed:
        print(f"ERROR the results files changed while recording: {changed}")
        return 1
    print(f"recorded {len(results)} cells ({a.block}) into {out}; results files unchanged: "
          + ", ".join(f"{rel(p)} {s[:16]}" for p, s in zip(ps, hashes)))
    return 0


# ------------------------------------------------------------------------------------------------ verdict and route
def verdict(lower: float, upper: float, gate_met: bool, per_copy_d: list[float]) -> str:
    """Section 4: no verdict below the gate; HELPS lower > 0 and all three per-copy d > 0 (before the loophole review);
    HURTS upper < 0; else NO MEASURED READING."""
    if not gate_met:
        return TNL
    if lower > 0 and len(per_copy_d) == len(COPIES) and all(d > 0 for d in per_copy_d):
        return HELPS
    if upper < 0:
        return HURTS
    return NMR


def route(v: str, upper: float, loophole_clean: bool | None = None) -> str:
    """Section 8 item 1 (Round 19 Q8): the verdict first, then the route. `loophole_clean` None: not yet reviewed."""
    if v == TNL:
        return ROUTE_MONEY_TNL
    if upper < MEANINGFUL:
        return ROUTE_SET_ASIDE
    if v == HELPS:
        return ROUTE_BASE if loophole_clean else ROUTE_PENDING
    return ROUTE_NEW_REASON


# ------------------------------------------------------------------------------------------------ readout
def bound_cells(validity: str, results: list[str], block: str, inputs: dict) -> dict[str, dict]:
    V = load_validity(resolve(validity), block)
    inputs[rel(resolve(validity))] = sha256_file(resolve(validity))
    ps, raw, hashes = s11.read_bound(results, V)
    inputs.update({rel(p): s for p, s in zip(ps, hashes)})
    cells, bad = structure([j for p in ps for j in json.loads(raw[p])["results"]], block)
    deals = list(block_of(block))
    for n, j in cells.items():
        b = {int(r["seed"]): float(r["blinds"]) for r in j["rows"]}
        bad += s10.coverage(n, list(b), block_of(block))
        if sc.identity_sha256(j.get("identity")) != V["cells"][n]["identity_sha256"]:
            bad.append(f"{n}: identity differs from the validated cell's")
        if any(float(V["cells"][n]["blinds"].get(str(s), "nan")) != b.get(s) for s in deals):
            bad.append(f"{n}: per-deal blinds differ from the validated cell")
    if bad:
        raise Refused(bad)
    return cells


def vec(job: dict, deals: list[int]) -> np.ndarray:
    b = {int(r["seed"]): float(r["blinds"]) for r in job["rows"]}
    return np.array([b[s] for s in deals])


def contrast_of(cells: dict, x: str, y: str, arm: str, deals: list[int]) -> dict:
    xs = [vec(cells[cell(x, k, arm)], deals) for k in COPIES]
    ys = [vec(cells[cell(y, k, arm)], deals) for k in COPIES]
    c = s15.contrast(xs, ys, deals, Z95)
    ex = [s14.early_blinds(cells[cell(x, k, arm)], deals) for k in COPIES]
    ey = [s14.early_blinds(cells[cell(y, k, arm)], deals) for k in COPIES]
    c["antes_1_4"] = s15.contrast(ex, ey, deals, Z95)
    c["from_ante_5"] = s15.contrast([a - b for a, b in zip(xs, ex)], [a - b for a, b in zip(ys, ey)], deals, Z95)
    return {"x": f"{x}+{arm}", "y": f"{y}+{arm}", **c}


def compute(fresh: dict, panel: dict | None, G: dict) -> dict:
    deals = list(FRESH)
    R: dict = {"z": Z95, "k": 1, "G": GATE_G, "meaningful": MEANINGFUL}
    P = contrast_of(fresh, TEACHER, CONTROL, "AO", deals)
    per = [p["d"] for p in P["copies"]]
    P["per_copy_spread_sd"] = float(np.std(per, ddof=1))
    P["gate"] = G["rule"]
    P["verdict"] = verdict(P["lower"], P["upper"], G["rule"]["met"], per)
    P["route_if_loophole_clean"] = route(P["verdict"], P["upper"], True)
    R["primary"] = P
    R["fresh_descriptive"] = {"d_minus_c": contrast_of(fresh, SECOND, CONTROL, "AO", deals),
                              "t_minus_d": contrast_of(fresh, TEACHER, SECOND, "AO", deals)}
    if panel is not None:
        pd = list(PANEL)
        R["panel_descriptive"] = {f"{x}_{y}_{arm}": contrast_of(panel, x, y, arm, pd)
                                  for arm in ("A", "AO") for x, y in ((TEACHER, CONTROL), (SECOND, CONTROL))}
    ob = {}
    for run in RUNS_NEW:
        per_c = {k: s16.obelisk_stats(fresh[cell(run, k, "AO")].get("blinds", []), fresh[cell(run, k, "AO")].get("hands", []))
                 for k in COPIES}
        p, r = s16.obelisk_lines(f"{run}+AO", per_c, label=lambda k, run=run: cell(run, k, "AO"))
        ob[run] = {"pooled": p, "per_copy": r}
    R["obelisk"] = ob
    return R


def contrast_lines(label: str, c: dict, n: int) -> list[str]:
    lines = [f"{label} = {c['x']} minus {c['y']}, deal-paired, blinds beaten"]
    for p in c["copies"]:
        lines.append(f"   copy {p['copy']}: {p['mean_x']:.3f} vs {p['mean_y']:.3f}; d {fmt(p['d'], p['h'])}; better "
                     f"{p['better']} / worse {p['worse']} / same {p['same']}; wins {p['wins_x']} vs {p['wins_y']}")
    lines.append(f"   D (copies-mean per deal, {n} deals): {fmt(c['D'], c['h'])} (95%; unrounded lower {c['lower']!r}, "
                 f"upper {c['upper']!r})")
    lines.append(f"   Antes 1-4: D {fmt(c['antes_1_4']['D'], c['antes_1_4']['h'])}; from Ante 5: D "
                 f"{fmt(c['from_ante_5']['D'], c['from_ante_5']['h'])}")
    return lines


def text(R: dict, G: dict) -> list[str]:
    P = R["primary"]
    lines = gate_lines(G)
    lines.append("Primary (k = 1, z = 1.96, 95%); deal uncertainty over the 2,000 fresh deals, conditional on these three "
                 "trained pairs")
    lines += contrast_lines("P", P, len(FRESH))
    lines.append(f"   across-copy sd of the per-copy d: {P['per_copy_spread_sd']:.3f}")
    lines.append(f"   VERDICT P: {P['verdict']}" + (" (subject to the loophole review)" if P["verdict"] == HELPS else ""))
    lines.append(f"   route (section 8 item 1; with a clean loophole review): {P['route_if_loophole_clean']}")
    lines.append("Descriptive (fresh block, AO):")
    for lab, c in R["fresh_descriptive"].items():
        lines += contrast_lines(lab, c, len(FRESH))
    if "panel_descriptive" in R:
        lines.append("Descriptive (panel 100000-100299, reused deals):")
        for lab, c in R["panel_descriptive"].items():
            lines += contrast_lines(lab, c, len(PANEL))
    lines.append("Obelisk tracking line (standing owner item; shop16_check's code; fresh AO cells):")
    for o in R["obelisk"].values():
        lines += [f"   {x}" for x in o["pooled"] + o["per_copy"]]
    lines.append("Diagnostics (counts, no CIs):")
    for nm, dg in R["diagnostics"].items():
        ms = "n/a" if dg["mean_steps"] is None else f"{dg['mean_steps']:.0f}"
        lines.append(f"   {nm}: games {dg['games']}, wins {dg['wins']}, 18+ blinds {dg['games_18plus']}, mean steps {ms}, "
                     f"final ante {dg['final_ante']}; AO {dg['ao']}; loophole {dg['loophole']}")
    return lines


def cmd_readout(a) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists (a readout is never overwritten)")
        return 1
    inputs: dict[str, str] = {}
    head = ["shop18 readout: teacher v2 (shop18t) vs plain (shop18c), and shop18d, from the shop13c finals, obs v2, greedy"]
    try:
        G = load_gate(resolve(a.gate))
        inputs[rel(resolve(a.gate))] = sha256_file(resolve(a.gate))
        fresh = bound_cells(a.fresh_validity, a.fresh_results, "fresh", inputs)
        panel = bound_cells(a.panel_validity, a.panel_results, "panel", inputs) if a.panel_validity else None
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        print("\n".join(head + [f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"])]
                        + ["NO READOUT"]))
        return 1
    R = compute(fresh, panel, G)
    R["diagnostics"] = {n: s11.diagnostics(j) for n, j in fresh.items()}
    if panel is not None:
        R["diagnostics"].update({n: s11.diagnostics(j) for n, j in panel.items()})
    R["valid"] = True
    lines = head + ["inputs: " + ", ".join(f"{p} {s[:16]}" for p, s in inputs.items())] + text(R, G)
    print("\n".join(lines))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s11.to_json({"tool": READOUT_TOOL, "inputs": inputs, **R}), indent=1, sort_keys=True) + "\n")
    out.with_suffix(".txt").write_text("\n".join(lines) + "\n")
    return 0


def decision(R: dict, loophole: str) -> dict:
    P = R["primary"]
    clean = loophole == "clean"
    v = P["verdict"]
    final = v if v != HELPS else (HELPS if clean else "HELPS (pending the loophole review)")
    return {"verdict": final, "route": route(v, float(P["upper"]), clean), "lower": float(P["lower"]),
            "upper": float(P["upper"]), "gate_met": bool(P["gate"]["met"]), "loophole": loophole}


def cmd_decide(a) -> int:
    try:
        R = json.loads(resolve(a.readout).read_text())
        if R.get("tool") != READOUT_TOOL or R.get("valid") is not True:
            raise Refused(f"{a.readout} is not a valid {READOUT_TOOL} JSON")
    except (Refused, OSError, ValueError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)])))
        return 1
    d = decision(R, a.loophole)
    print(f"verdict {d['verdict']}; P {d['lower']!r} .. {d['upper']!r}; gate {'MET' if d['gate_met'] else 'NOT MET'}; "
          f"loophole review {d['loophole']}")
    print(f"route: {d['route']}")
    print(json.dumps(d, sort_keys=True))
    return 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("verify-pins")
    s.add_argument("--pins", required=True)
    s = sub.add_parser("expected")
    s.add_argument("--out", required=True)
    s = sub.add_parser("validity")
    s.add_argument("--block", required=True, choices=tuple(BLOCKS))
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--expected", required=True)
    s.add_argument("--json-out", required=True)
    s = sub.add_parser("gate")
    s.add_argument("--labels-root", required=True)
    s.add_argument("--json-out", required=True)
    s = sub.add_parser("record")
    s.add_argument("--block", required=True, choices=tuple(BLOCKS))
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--data-out", required=True)
    s.add_argument("--entry", default=None)
    s = sub.add_parser("readout")
    s.add_argument("--fresh-validity", required=True)
    s.add_argument("--fresh-results", nargs="+", required=True)
    s.add_argument("--panel-validity", default=None)
    s.add_argument("--panel-results", nargs="+", default=None)
    s.add_argument("--gate", required=True)
    s.add_argument("--out", required=True)
    s = sub.add_parser("decide")
    s.add_argument("--readout", required=True)
    s.add_argument("--loophole", required=True, choices=("clean", "pending"))
    a = p.parse_args(sys.argv[1:] if argv is None else argv)
    return {"verify-pins": cmd_verify_pins, "expected": cmd_expected, "validity": cmd_validity, "gate": cmd_gate,
            "record": cmd_record, "readout": cmd_readout, "decide": cmd_decide}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
