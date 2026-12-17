"""Panel validity of a finished v3 evaluation, before any of it is recorded or reported (notes/minimum_tests.md items 4
and 5; checkpoint 3 review, notes/decisions/advisor/upgrade130_cp3_astra.md). `notes/decisions/v3/ablation_a/
export_rows.py` runs it before it prints or appends a row, and the No-AO supervisor runs it after the evaluation:

    python scripts/panel_valid.py EVAL_OUT        # exit 0 = VALID

It reads EVAL_OUT/v3_eval.json and EVAL_OUT/results.json (or its finalized .gz), never summary.json alone:
- the pin: block `BLOCK` and the first `N_DEALS` deals, the deals every v3 recipe is recorded on;
- the copies: exactly `<run>_s1`, `_s2`, `_s3` (`SEEDS`), the same in the pin and in results.json, one result each;
  each model is its own run folder's final.zip (`<run>_sK/final.zip`), and the file's sha256 equals the pin's
  model_sha256 and the final.zip line of that run folder's artifacts.jsonl;
- the games (`v3_eval.summarize`, the readout's own rules): every copy played each deal once and nothing else, and per
  copy no masked action was taken, no game hit a dead end, every game has its game_end row and none was truncated.
  A2, v3.0 and Ablation A had 0 masked actions, dead ends and truncations in all 9,000 V3_DEV games
  (ablation_a2/readout.json), so any nonzero count is refused, never read as normal;
- the joker-order rule (`ao_check.failures`, the CLI rule): a no-reorder arm shows no AO firing or scripted swap, an
  AO arm shows that AO ran.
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
            r = json.loads(line)
            if r.get("file") == name:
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


def problems(out: Path) -> list[str]:
    """Every reason the panel at `out` is not a result (module docstring); empty when it is valid."""
    import ao_check
    import v3_eval as ve
    from raw_files import read_bytes
    out = Path(out)
    pin = json.loads((out / "v3_eval.json").read_text())
    data = json.loads(read_bytes(out / "results.json"))
    bad = []
    if (pin["block"], pin["n"], data.get("block"), data.get("n")) != (BLOCK, N_DEALS, BLOCK, N_DEALS):
        bad.append(f"deals: pin {pin['block']} n={pin['n']}, results {data.get('block')} n={data.get('n')}; "
                   f"want {BLOCK} n={N_DEALS}")
    names = sorted(pin["copies"])
    runs = {n.rsplit("_s", 1)[0] for n in names}
    agents = sorted(r["agent"] for r in data["results"])
    if len(runs) != 1 or names != [f"{next(iter(runs))}_s{k}" for k in SEEDS]:
        bad.append(f"copies: {names}; want one run's _s{', _s'.join(map(str, SEEDS))}")
    if agents != names:
        bad.append(f"results.json holds {agents}, the pin {names}: one result per pinned copy")
    for name in names:
        bad += model_problems(name, pin["copies"][name])
    try:
        s = ve.summarize(data)
    except SystemExit as e:
        return bad + [f"games: {e}"]
    for name, c in s["copies"].items():
        counts = {k: c[k] for k in ("masked_taken", "dead_ends", "truncations")}
        if c["games"] != N_DEALS or any(counts.values()):
            bad.append(f"{name}: {c['games']} games, " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    arm = ve.results_arm(data)
    for r in data["results"]:
        if r["arm"] == arm and (gone := [s for s, g in ve.game_records(r).items() if g["outcome"] is None]):
            bad.append(f"{r['agent']}: {len(gone)} games without a game_end row (deals {gone[:5]})")
    bad += [f"ao_check: {x}" for x in ao_check.failures(data)]
    return bad


def main() -> int:
    out = Path(sys.argv[1])
    bad = problems(out)
    for line in bad:
        print(f"FAIL {line}")
    print(f"{out}: PANEL {'VALID' if not bad else 'INVALID'}")
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
