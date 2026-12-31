"""Export the V3_DEV results that stopped reaching data/ on 26 Dec 2026.

Usage: PY notes/decisions/v3/champion_closeout/export_missing.py HOME [--write]     (without --write: checks and prints)

Every row passes scripts/panel_valid.py unchanged, through scripts/export_v3_rows.py. Two finished panels need a view
first, built in a temporary folder:
- archived models moved from jobs/ to archive/: the view names the archived file; the gate still compares its sha256
  with the panel's pin and with the run's artifacts.jsonl;
  Those two archives (hm_fork100m, synergy_stack) did not keep artifacts.jsonl, so today's gate cannot repeat that one
  line. It is excused only when the gate's own PASS from the run, ledger included, is in the archive (`gate`);
- the anneal_200m panel replays the champion beside s7-s9: the view holds s7-s9 only.
Screens (one copy per arm, 20M to 120M steps), milestones and V3_CONF_1 have no CSV rows, as before 26 Dec: their summary.json is
copied under data/jackdaw_1.3.0/. A rerun writes nothing that is already there.
"""
import gzip
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
import export_v3_rows as ex  # noqa: E402

DATA = ROOT / "data" / "jackdaw_1.3.0"
M = 1_000_000
C, C3, P = "jobs/v3_synergy_compact/", "jobs/v3_synergy_compact_300m/", "jobs/v3_synergy_prior/"
F, S = "archive/v3_hand_moves_fork100m/", "archive/v3_synergy_stack_v2/"

# (panel, recipe, steps, training code commit, run, training seeds, folder that holds the archived models or None)
ROWS = [
    (F + "eval/v3_hm_fork100m_s1-3_hm_fork100m_dev", "v3-hand-moves-fork100m-200m", 200 * M, "4c53b1e3", "v3_hm_fork100m", (1, 2, 3), F + "models/jackdaw_1.3.0"),
    (S + "eval/v3_synergy_stack_s1-3_synergy_stack_dev", "v3-synergy-stack-200m", 200 * M, "a7c7713f", "v3_synergy_stack", (1, 2, 3), S + "models/jackdaw_1.3.0"),
    (P + "eval/v3_synergy_prior_200m_dev", "v3-synergy-prior-200m", 200 * M, "e2751e75", "v3_synergy_prior", (1, 2, 3), None),
    (C + "eval/v3_synergy_compact_200m_dev", "v3-synergy-compact-200m", 200 * M, "56ba957d", "v3_synergy_compact", (1, 2, 3), None),
    (C3 + "eval/v3_synergy_compact_300m_300m_dev", "v3-synergy-compact-300m", 300 * M, "d4fdc9f6", "v3_synergy_compact_300m", (4, 5, 6), None),
    ("jobs/v3_anneal_200m/run/eval_v3_dev_200m", "v3-anneal-200m", 200 * M, "7d7c4467", "v3_anneal_200m", (7, 8, 9), None),
]
# data/ name (without the _summary.json / _v3_eval.json ending) -> panel; v3_eval.json is kept for finals only
FINALS = {
    "v3_hm_fork100m_s1-3_200M_V3_DEV": ROWS[0][0], "v3_synergy_stack_s1-3_200M_V3_DEV": ROWS[1][0],
    "v3_synergy_prior_s1-3_200M_V3_DEV": ROWS[2][0], "v3_synergy_compact_s1-3_200M_V3_DEV": ROWS[3][0],
    "v3_synergy_compact_s1-3_200M_V3_CONF_1": C + "eval/v3_synergy_compact_200m_conf1",
    "v3_synergy_compact_300m_s4-6_300M_V3_DEV": ROWS[4][0],
    "v3_anneal_200m_s7-9_and_compact_s1-3_200M_V3_DEV": ROWS[5][0],
    "v3_sell_floor_screen_50M_V3_DEV": "jobs/v3_sell_floor_screen/run/eval_v3_dev_50m",
    "v3_capacity_sell_anneal_50M_V3_DEV": "jobs/v3_capacity_sell_anneal/run/eval_v3_dev_50m",
    "v3_capacity_lr_screen_50M_V3_DEV": "jobs/v3_capacity_lr_screen/run/eval_v3_dev_50m",
}
MILESTONES = {
    "v3_hm_fork100m_s1-3_150M_V3_DEV": F + "eval/v3_hm_fork100m_s1-3_hm_fork100m_150m_dev",
    **{f"v3_synergy_stack_s1-3_{m}M_V3_DEV": f"{S}eval/v3_synergy_stack_s1-3_synergy_stack_{m}m_dev" for m in (100, 150)},
    **{f"v3_synergy_prior_s1-3_{m}M_V3_DEV": f"{P}eval/v3_synergy_prior_{m}m_dev" for m in (100, 150)},
    **{f"v3_synergy_compact_s1-3_{m}M_V3_DEV": f"{C}eval/v3_synergy_compact_{m}m_dev" for m in (100, 150)},
    **{f"v3_synergy_compact_300m_s4-6_{m}M_V3_DEV": f"{C3}eval/v3_synergy_compact_300m_{m}m_dev" for m in (150, 200, 250)},
    **{f"v3_optc_{n.split('_20m')[0]}_20M_V3_DEV": f"{P}eval/option_c/{n}" for n in ("c0_20m_dev_v1", "c1_20m_dev", "c2_20m_dev", "c3_20m_dev")},
    **{f"v3_synergy_compact_screen_{n.removesuffix('_dev').replace('20m', '20M').replace('40m', '40M')}_V3_DEV": f"{C}screen/eval/{n}"
       for n in ("c1_twosided_40m_dev", "c1_floor_20m_dev", "c1_floor_g997_20m_dev", "c1_floor_g997_40m_dev",
                 "c1_floor_g997_lite_20m_dev", "fork100m_floor_120m_dev", "fork100m_anneal_120m_dev", "fork100m_anneal004_120m_dev")},
}


def view(home: Path, tmp: Path, panel: str, run: str, seeds, models: str | None) -> Path:
    """`panel` as the gate needs it: this run's copies only, models at their archived path. The panel itself when it
    already is."""
    src = home / panel
    pin = json.loads((src / "v3_eval.json").read_text())
    names = {f"{run}_s{k}" for k in seeds}
    if set(pin["copies"]) == names and models is None:
        return src
    data = json.loads(gzip.decompress((src / "results.json.gz").read_bytes()))
    pin["copies"] = {n: c for n, c in pin["copies"].items() if n in names}
    data["results"] = [r for r in data["results"] if r["agent"] in names]
    if models:
        for n, c in pin["copies"].items():
            c["model"] = str(home / models / n / "final.zip")
        for r in data["results"]:
            r["model"] = pin["copies"][r["agent"]]["model"]
    out = tmp / run
    out.mkdir()
    (out / "v3_eval.json").write_text(json.dumps(pin))
    (out / "results.json").write_text(json.dumps(data))
    st = (src / "summary.json").stat()
    (out / "summary.json").write_text("{}")          # only its time is read (evaluated_utc)
    os.utime(out / "summary.json", (st.st_atime, st.st_mtime))
    return out


def gate(home: Path, v: Path, panel: str, seeds) -> dict:
    """The validated readout of view `v`. Refuses any problem except a ledger that was never archived, and that one too
    unless the archive holds the gate's PASS from the run."""
    bad, s = ex.panel_valid.check(v, None, seeds)
    no_ledger = [b for b in bad if b.endswith("is not its artifacts.jsonl final.zip line (None)")]
    if len(no_ledger) < len(bad):
        raise SystemExit(f"{panel}: not valid:\n  " + "\n  ".join(bad))
    if no_ledger:
        logs = (home / panel).parents[1] / "logs"
        line = f"{'/'.join(Path(panel).parts[-2:])}: PANEL VALID"
        if not any(line in f.read_text() for f in logs.rglob("*_panel_valid.txt")):
            raise SystemExit(f"{panel}: no ledger and no PASS from the run")
        print(f"  {len(no_ledger)} ledger lines excused: PASS from the run is in {logs.relative_to(home)}")
    return s


def main() -> None:
    home, write = Path(sys.argv[1]).resolve(), "--write" in sys.argv
    csv_path = DATA / "v3_dev_eval.csv"
    have = {(r.split(",")[0], r.split(",")[1]) for r in csv_path.read_text().splitlines()[1:]}
    with tempfile.TemporaryDirectory() as t:
        for panel, recipe, steps, code, run, seeds, models in ROWS:
            if (recipe, "pooled") in have:
                print(f"{recipe}: already recorded")
                continue
            v = view(home, Path(t), panel, run, seeds, models)
            s = gate(home, v, panel, seeds)
            ex.panel_valid.validated_summary = lambda *a, _s=s, **k: _s     # ex.rows reads this gated readout
            new = ex.rows(v, recipe, steps, code, seeds)
            print(recipe, [r[7] for r in new], f"{new[-1][8]:.2%}", new[-1][-1])
            if write:
                ex.append_rows(v, csv_path, new)
    n = 0
    for name, panel in [*FINALS.items(), *MILESTONES.items()]:
        for kind in ("summary",) + (("v3_eval",) if name in FINALS else ()):
            src, dst = home / panel / f"{kind}.json", DATA / f"{name}_{kind}.json"
            if dst.exists():
                if dst.read_bytes() != src.read_bytes():
                    raise SystemExit(f"{dst} exists with other content")
                continue
            json.loads(src.read_text())
            n += 1
            if write:
                shutil.copyfile(src, dst)
    print(f"{n} summary/pin files {'copied' if write else 'to copy'}")


main()
