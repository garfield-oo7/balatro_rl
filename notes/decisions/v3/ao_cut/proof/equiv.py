"""Old evaluation path vs new: same model, same deals, identical outputs (design.md section 3.1).

    PY equiv.py setup RUNROOT                          # scratch V3 copy of A2 copy 1 (read-only source)
    PY equiv.py play SCRIPTS RUNROOT OUT N CHUNKS      # v3_eval.play from the scripts/ folder SCRIPTS
    PY equiv.py compare OUT_A OUT_B                    # exit 0 when identical apart from timing
    PY equiv.py cut OUT K                              # drop the last K lines of every checkpoint file and results.json

`setup` copies A2 copy 1's final.zip into RUNROOT/a2drv_s1/ with a manifest whose args have no joker layer and whose
engine block is this checkout's (route, v2 digest, jackdaw commit), so `v3_eval.copy_spec` takes it as a V3 copy. The
network only drives the games; nothing here is a result. `play` adds the block TEST at 1,097,000 (test deals, outside
every panel) to `v3_eval.BLOCKS` and calls `v3_eval.play` with one torch thread per worker.
`compare` reads results.json, every ckpt/*.jsonl line and v3_eval.json of both outputs, removes every `seconds` field,
and compares the JSON text (key order and NaN tokens included). It also prints coverage counts and fails when any is
zero, so a run that never reaches a shop cannot pass. `planet_buys` is reported but not required: under the v3 action
set the network buys shop Planets with BuyAndUse, never BuyCard (0 of 251 Planet purchases in the 50 test deals);
tests/test_v3_play.py covers that counter.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

DRIVER = Path.home() / "personal_projects/balatro_rl/jobs/v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s1"
TEST_OFFSET = 1_097_000
COPY = "a2drv_s1"


def setup(root: Path) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "scripts"))
    import balatro_native as bn
    import native_eval as ne
    import public_view as pv
    run = root / COPY
    run.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DRIVER / "final.zip", run / "final.zip")
    m = json.loads((DRIVER / "manifest.json").read_text())
    m["args"].pop("joker_layer", None)
    m.pop("joker_layer", None)
    m.pop("recoveries", None)
    m["engine"].update(route="native", v2_digest=pv.digest(), jackdaw_source_commit=bn.JACKDAW_SHA,
                       module_sha256=ne.engine_block()["module_sha256"], obs_version="v3")
    (run / "manifest.json").write_text(json.dumps(m, indent=2))
    print(run / "final.zip", hashlib.sha256((run / "final.zip").read_bytes()).hexdigest())


def play(scripts: Path, root: Path, out: Path, n: int, chunks: int) -> None:
    sys.path.insert(0, str(scripts.resolve()))
    import v3_eval as ve
    assert Path(ve.__file__).resolve().parent == scripts.resolve(), ve.__file__
    ve.BLOCKS["TEST"] = TEST_OFFSET
    specs = ve.copy_specs([root / COPY / "final.zip"])
    workers = min(2, chunks)
    data = ve.play(specs, "TEST", n, out, workers, 1, chunks)
    (out / "summary.json").write_text(json.dumps(ve._round(ve.summarize(data)), indent=2))   # noqa: SLF001


def _strip(x):
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if k != "seconds"}
    if isinstance(x, list):
        return [_strip(v) for v in x]
    return x


def _text(obj) -> str:
    return json.dumps(_strip(obj))


def outputs(out: Path) -> dict[str, str]:
    """Every compared document of one output, as stripped JSON text."""
    docs = {"results.json": _text(json.loads((out / "results.json").read_text())),
            "v3_eval.json": _text(json.loads((out / "v3_eval.json").read_text())),
            "summary.json": (out / "summary.json").read_text()}
    for f in sorted((out / "ckpt").glob("*.jsonl")):
        docs[f"ckpt/{f.name}"] = "\n".join(_text(json.loads(line)) for line in f.read_text().splitlines() if line)
    return docs


def coverage(out: Path) -> dict[str, int]:
    data = json.loads((out / "results.json").read_text())
    c = dict.fromkeys(("games", "shop_visits", "rerolls", "joker_buys", "planet_buys", "pack_picks", "packs_opened",
                       "interest", "events", "hand_events", "joker_order", "hands", "blinds"), 0)
    for r in data["results"]:
        for row in r["rows"]:
            c["games"] += 1
            c["shop_visits"] += len(row["visits"])
            c["interest"] += len(row["interest"].split())
            for v in row["visits"]:
                for k in ("rerolls", "joker_buys", "planet_buys", "pack_picks", "packs_opened"):
                    c[k] += v[k]
        for k in ("events", "hand_events", "joker_order", "hands", "blinds"):
            c[k] += len(r[k])
    return c


def compare(a: Path, b: Path) -> int:
    da, db = outputs(a), outputs(b)
    bad = 0
    for k in sorted(set(da) | set(db)):
        if da.get(k) != db.get(k):
            bad += 1
            print(f"DIFF {k}: {'missing in ' + str(b) if k not in db else 'missing in ' + str(a) if k not in da else ''}")
            if k in da and k in db:
                x, y = da[k], db[k]
                i = next((i for i in range(min(len(x), len(y))) if x[i] != y[i]), min(len(x), len(y)))
                print(f"  first difference at char {i}:\n  A ...{x[max(0, i - 120):i + 120]}\n  B ...{y[max(0, i - 120):i + 120]}")
        else:
            print(f"same {k} ({len(da[k])} chars)")
    cov = coverage(a)
    print("coverage", json.dumps(cov))
    zero = [k for k, v in cov.items() if v == 0 and k != "planet_buys"]
    if zero:
        print("COVERAGE ZERO:", zero)
    print("IDENTICAL" if not bad and not zero else "NOT IDENTICAL" if bad else "IDENTICAL BUT COVERAGE ZERO")
    return int(bool(bad or zero))


def cut(out: Path, k: int) -> None:
    for f in sorted((out / "ckpt").glob("*.jsonl")):
        lines = f.read_text().splitlines(keepends=True)
        f.write_text("".join(lines[:-k]))
        print(f"{f.name}: {len(lines)} -> {len(lines[:-k])} lines")
    for name in ("results.json", "summary.json"):
        (out / name).unlink(missing_ok=True)


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    if cmd == "setup":
        setup(Path(a[0]))
    elif cmd == "play":
        play(Path(a[0]), Path(a[1]), Path(a[2]), int(a[3]), int(a[4]))
    elif cmd == "compare":
        sys.exit(compare(Path(a[0]), Path(a[1])))
    elif cmd == "cut":
        cut(Path(a[0]), int(a[1]))
    else:
        sys.exit(__doc__)
