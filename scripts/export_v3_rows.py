"""Turn a finished scripts/v3_eval.py output into data/v3/v3_dev_eval.csv rows (one per copy, then pooled).

Usage: PY scripts/export_v3_rows.py EVAL_OUT RECIPE TRAIN_STEPS CODE [--append data/v3/v3_dev_eval.csv] [--seeds K ...]
(--seeds: the copies' training seeds when they are not 1 2 3, passed to the panel gate), with PY the job
copy's Python (the panel gate imports v3_eval, which needs the job's packages; a bare python3 has none).
Without --append, prints the rows. Neither happens unless `scripts/panel_valid.py` finds the panel valid (three
expected models with pinned identities, 1,000 V3_DEV deals each, no masked action, dead end or truncation, the
joker-order rule): `rows` refuses an invalid panel. The rows go to the file of the jackdaw version they were played on
(build_results_page.V3_ROW_FILES: 0.2.3 in data/v3/, 1.3.0 in data/jackdaw_1.3.0/), read from v3_eval.json's engine
block (`engine_of`); --append to another engine's file is refused, and a new file starts with the header.
Columns follow the CSV's header; evaluated_utc is summary.json's mtime (UTC, minutes) and lines end in CRLF (csv
default), the same rules that produced the v3.0 rows (checked: re-running this on jobs/v3/run/eval/v3_0_30M_dev
reproduces them byte for byte).
"""
import csv
import datetime as dt
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import panel_valid  # noqa: E402
from build_results_page import DATA, V3_ROW_FILES  # noqa: E402

#: jackdaw source commit of a native evaluation (v3_eval.json `engine`) -> the version its rows are filed under
ENGINE_BY_COMMIT = {
    "8eb474efd23f21eb12bc4f68648512a808fdfdcd": "1.3.0",
    "02635fb9654c23359ad422b77a8da5937c4f622d": "1.3.0",
    "8a26e59a9675eb4bb63a3ae94ca9cf43f1e6e975": "1.3.0",
    "cb107f4d17a10c8e098233678f9c6dae4c020a44": "0.2.3",
}

HEADER = ("recipe,copy,train_steps,block,deal_first,n,arm,wins,win_rate,win_lo95,win_hi95,mean_blinds,"
          + ",".join(f"boss_beaten_a{i}" for i in range(1, 9))
          + ",forced_exits,truncations,dead_ends,masked_taken,ao1_firings,ao1_changed,median_dollars_a5_shop,"
          "median_dollars_a8_shop,model_sha256,code,evaluated_utc").split(",")


def rows(out: Path, recipe: str, steps: int, code: str, seeds: tuple[int, ...] | None = None) -> list[list]:
    s = panel_valid.validated_summary(out, seeds=seeds)   # recomputed from results.json; a stale summary.json is never read
    meta = json.loads((out / "v3_eval.json").read_text())
    when = dt.datetime.fromtimestamp((out / "summary.json").stat().st_mtime, dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    res = []
    for name, c in [*s["copies"].items(), ("pooled", s["pooled"])]:
        sha = meta["copies"][name]["model_sha256"] if name != "pooled" else ""
        res.append([recipe, name, steps, s["block"], s["seed_offset"], c["games"], meta["arm"], c["wins"], c["win_rate"],
                    *c["win_rate_wilson95"], c["mean_blinds"], *(c["ante_boss_beaten"][str(i)] for i in range(1, 9)),
                    c["forced_exits"], c["truncations"], c["dead_ends"], c["masked_taken"], c["ao1_firings"],
                    c["ao1_changed"], c["median_dollars_ante5_shop"], c["median_dollars_ante8_shop"], sha, code, when])
    return res


def engine_of(meta: dict) -> str:
    """The jackdaw version an evaluation played on: the native pin's jackdaw commit (unit 6.3 on), or 0.2.3 for a pin
    with no engine block (every v3_eval output before unit 6.3 played the Python route on the 0.2.3 wheel)."""
    if "engine" not in meta:
        return "0.2.3"
    commit = meta["engine"]["jackdaw_source_commit"]
    if commit not in ENGINE_BY_COMMIT:
        raise SystemExit(f"jackdaw commit {commit} has no version in ENGINE_BY_COMMIT")
    return ENGINE_BY_COMMIT[commit]


def append_rows(out: Path, path: Path, new: list[list]) -> None:
    """Append to the engine's own rows file (a new file gets the header first); another engine's file is refused."""
    engine = engine_of(json.loads((out / "v3_eval.json").read_text()))
    if path.resolve() != (DATA / V3_ROW_FILES[engine]).resolve():
        raise SystemExit(f"{out} played on jackdaw {engine}: its rows go to data/{V3_ROW_FILES[engine]}, not {path}")
    buf = io.StringIO()
    if not path.exists():
        csv.writer(buf).writerow(HEADER)
    else:
        assert path.read_text().splitlines()[0].rstrip("\r").split(",") == HEADER, "CSV header changed"
    csv.writer(buf).writerows(new)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="") as f:
        f.write(buf.getvalue())


def main() -> None:
    a = sys.argv[1:]
    append, seeds = None, None
    if "--seeds" in a:
        i = a.index("--seeds")
        j = i + 1
        while j < len(a) and a[j].isdigit():
            j += 1
        seeds = tuple(int(x) for x in a[i + 1:j])
        del a[i:j]
    if "--append" in a:
        i = a.index("--append")
        append = Path(a[i + 1])
        del a[i:i + 2]
    out, recipe, steps, code = Path(a[0]), a[1], int(a[2]), a[3]
    if append:
        append_rows(out, append, rows(out, recipe, steps, code, seeds))
    else:
        buf = io.StringIO()
        csv.writer(buf).writerows(rows(out, recipe, steps, code, seeds))
        sys.stdout.write(buf.getvalue())


if __name__ == "__main__":
    main()
