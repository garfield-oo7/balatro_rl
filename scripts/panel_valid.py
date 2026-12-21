"""Panel validity of a finished v3 evaluation, before any of it is recorded or reported (notes/minimum_tests.md items 4
and 5; checkpoint 3 review, notes/decisions/advisor/upgrade130_cp3_astra.md). `notes/decisions/v3/ablation_a/
export_rows.py` runs it before it prints or appends a row, and the No-AO supervisor runs it after the evaluation:

    python scripts/panel_valid.py EVAL_OUT [--run RUN] [--seeds K ...]   # exit 0 = VALID

It reads EVAL_OUT/v3_eval.json and EVAL_OUT/results.json (or its finalized .gz), never summary.json alone:
- the deals: the pin and results.json both on block `BLOCK`, its offset (`v3_eval.BLOCKS`) and `N_DEALS` deals, the
  deals every v3 recipe is recorded on;
- the copies: exactly `<run>_s1`, `_s2`, `_s3` (`SEEDS`; with --run, that run; --seeds names other training seeds,
  such as 4 5 6 for a second batch of three), the same in the pin and in
  results.json, one result each; each model is its own run folder's final.zip (`<run>_sK/final.zip`), and the file's
  sha256 equals the pin's model_sha256 and the final.zip line of that run folder's artifacts.jsonl; each result
  played its own pinned copy (model path and sha256) on the pin's arm (checkpoint 3 re-check,
  notes/decisions/advisor/upgrade130_cp3b_astra.md);
- the identity, for a native pin (one with an engine block, unit 6.3 on): the native route, the joker-order check
  on, and every result's identity engine and scoring code equal to the pin's, its joker-order check on and its
  stream present (`v3_eval` refuses a mixed restart; this
  checks the finished file). Older pins (Python route, 0.2.3) have no engine block and skip this;
- the games (`v3_eval.summarize`, the readout's own rules): every copy played each deal once and nothing else, and per
  copy no masked action was taken, no game hit a dead end, every game has its game_end row and none was truncated.
  A2, v3.0 and Ablation A had 0 masked actions, dead ends and truncations in all 9,000 V3_DEV games
  (ablation_a2/readout.json), so any nonzero count is refused, never read as normal;
- the joker-order rule (`ao_check.failures`, the CLI rule): a no-reorder arm shows no AO firing or scripted swap, an
  AO arm shows that AO ran.

`validated_summary` returns the readout recomputed from results.json, rounded and keyed as summary.json; the exporter
records that, never the saved summary.json.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

BLOCK = "V3_DEV"
N_DEALS = 1000
SEEDS = (1, 2, 3)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _ledger_sha(run: Path, name: str) -> str | None:
    """sha256 of `name` on its newest line of run/artifacts.jsonl, or None."""
    found = None
    if (run / "artifacts.jsonl").is_file():
        for line in (run / "artifacts.jsonl").read_text().splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("file") == name:
                found = r.get("sha256")
    return found


def model_problems(name: str, copy: dict) -> list[str]:
    """One copy's model: its run folder's final.zip, matching the pin and the ledger."""
    model = Path(copy["model"]).expanduser()
    if (model.name, model.parent.name) != ("final.zip", name):
        return [f"{name}: model {copy['model']} is not {name}/final.zip"]
    if not model.is_file():
        return [f"{name}: model {model} is missing"]
    got, led = _sha(model), _ledger_sha(model.parent, "final.zip")
    out = []
    if got != copy["model_sha256"]:
        out.append(f"{name}: model sha256 {got[:8]} is not the pin's {copy['model_sha256'][:8]}")
    if led != got:
        out.append(f"{name}: model sha256 {got[:8]} is not its artifacts.jsonl final.zip line ({str(led)[:8]})")
    return out


def problems(out: Path, run: str | None = None, seeds: tuple[int, ...] | None = None) -> list[str]:
    """Every reason the panel at `out` is not a result (module docstring); empty when it is valid. `run`: the run
    whose copies the panel must hold (any one run when None); `seeds`: their training seeds."""
    return check(out, run, seeds)[0]


def validated_summary(out: Path, run: str | None = None, seeds: tuple[int, ...] | None = None) -> dict:
    """The readout recomputed from results.json, rounded and keyed as v3_eval writes summary.json; refuses an invalid
    panel. Exports read this, never the saved summary.json, which a later or stale write could have changed."""
    bad, s = check(out, run, seeds)
    if bad:
        raise SystemExit(f"{out}: the panel is not valid, so no row is exported:\n  " + "\n  ".join(bad))
    return s


def check(out: Path, run: str | None = None, seeds: tuple[int, ...] | None = None) -> tuple[list[str], dict | None]:
    """(problems, the rounded readout or None) for the panel at `out`; `seeds` None means `SEEDS`."""
    seeds = SEEDS if seeds is None else seeds
    import ao_check
    import v3_eval as ve
    from raw_files import read_bytes
    out = Path(out)
    pin = json.loads((out / "v3_eval.json").read_text())
    data = json.loads(read_bytes(out / "results.json"))
    bad = []
    want_deals = (BLOCK, ve.BLOCKS[BLOCK], N_DEALS)
    for where, d in (("pin", pin), ("results", data)):
        if (d.get("block"), d.get("seed_offset"), d.get("n")) != want_deals:
            bad.append(f"deals: {where} {d.get('block')} offset {d.get('seed_offset')} n={d.get('n')}; "
                       f"want {BLOCK} offset {ve.BLOCKS[BLOCK]} n={N_DEALS}")
    names = sorted(pin["copies"])
    runs = {n.rsplit("_s", 1)[0] for n in names}
    agents = sorted(r["agent"] for r in data["results"])
    want = run or (next(iter(runs)) if len(runs) == 1 else None)
    if want is None or names != sorted(f"{want}_s{k}" for k in seeds):
        bad.append(f"copies: {names}; want {want or 'one run'}'s _s{', _s'.join(map(str, seeds))}")
    if agents != names:
        bad.append(f"results.json holds {agents}, the pin {names}: one result per pinned copy")
    for name in names:
        bad += model_problems(name, pin["copies"][name])
    for r in data["results"]:     # each result played its own pinned copy, on the pinned arm
        c = pin["copies"].get(r["agent"])
        if c is None:
            continue
        played = ((r.get("identity") or {}).get("model_sha256"), r.get("model"), r.get("arm"))
        if played != (c["model_sha256"], c["model"], pin["arm"]):
            bad.append(f"{r['agent']}: played model {str(played[0])[:8]} {played[1]} arm {played[2]}, the pin "
                       f"{c['model_sha256'][:8]} {c['model']} arm {pin['arm']}")
    if "engine" in pin:
        got = (pin.get("route"), (pin.get("joker_order") or {}).get("on"))
        if got != ("native", True):
            bad.append(f"identity: route and joker-order check {got}; want ('native', True)")
        for r in data["results"]:
            ident = r.get("identity") or {}
            if (ident.get("engine"), ident.get("code")) != (pin["engine"], pin["code"]):
                bad.append(f"identity: {r['agent']} was played on another engine or scoring code than the pin's")
            if (ident.get("joker_order") or {}).get("on") is not True or not isinstance(r.get("joker_order"), list):
                bad.append(f"identity: {r['agent']} ran without the joker-order check or its stream; the pin has it on")
    try:
        s = ve.summarize(data)
    except SystemExit as e:
        return bad + [f"games: {e}"], None
    for name, c in s["copies"].items():
        counts = {k: c[k] for k in ("masked_taken", "dead_ends", "truncations")}
        if c["games"] != N_DEALS or any(counts.values()):
            bad.append(f"{name}: {c['games']} games, " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    arm = ve.results_arm(data)
    for r in data["results"]:
        if r["arm"] == arm and (gone := [s for s, g in ve.game_records(r).items() if g["outcome"] is None]):
            bad.append(f"{r['agent']}: {len(gone)} games without a game_end row (deals {gone[:5]})")
    bad += [f"ao_check: {x}" for x in ao_check.failures(data)]
    return bad, json.loads(json.dumps(ve._round(s)))   # noqa: SLF001; summary.json's own rounding and key format


def main() -> int:
    import argparse
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("out", type=Path)
    p.add_argument("--run", help="the run whose copies the panel must hold, e.g. v3_noao")
    p.add_argument("--seeds", type=int, nargs="+", help="their training seeds (default 1 2 3)")
    a = p.parse_args()
    out = a.out
    bad = problems(out, a.run, tuple(a.seeds) if a.seeds else None)
    for line in bad:
        print(f"FAIL {line}")
    print(f"{out}: PANEL {'VALID' if not bad else 'INVALID'}")
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
