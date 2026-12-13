"""Turn a finished scripts/v3_eval.py output into data/v3/v3_dev_eval.csv rows (one per copy, then pooled).

Usage: python3 -I export_rows.py EVAL_OUT RECIPE TRAIN_STEPS CODE [--append data/v3/v3_dev_eval.csv]
Without --append, prints the rows. Columns follow the CSV's header; evaluated_utc is summary.json's mtime (UTC,
minutes) and lines end in CRLF (csv default), the same rules that produced the v3.0 rows (checked: re-running this on jobs/v3/run/eval/v3_0_30M_dev
reproduces them byte for byte).
"""
import csv
import datetime as dt
import io
import json
import sys
from pathlib import Path

HEADER = ("recipe,copy,train_steps,block,deal_first,n,arm,wins,win_rate,win_lo95,win_hi95,mean_blinds,"
          + ",".join(f"boss_beaten_a{i}" for i in range(1, 9))
          + ",forced_exits,truncations,dead_ends,masked_taken,ao1_firings,ao1_changed,median_dollars_a5_shop,"
          "median_dollars_a8_shop,model_sha256,code,evaluated_utc").split(",")


def rows(out: Path, recipe: str, steps: int, code: str) -> list[list]:
    s = json.loads((out / "summary.json").read_text())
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


def main() -> None:
    a = sys.argv[1:]
    append = None
    if "--append" in a:
        i = a.index("--append")
        append = Path(a[i + 1])
        del a[i:i + 2]
    out, recipe, steps, code = Path(a[0]), a[1], int(a[2]), a[3]
    buf = io.StringIO()
    csv.writer(buf).writerows(rows(out, recipe, steps, code))
    if append:
        assert append.read_text().splitlines()[0].rstrip("\r").split(",") == HEADER, "CSV header changed"
        with append.open("a") as f:
            f.write(buf.getvalue())
    else:
        sys.stdout.write(buf.getvalue())


if __name__ == "__main__":
    main()
