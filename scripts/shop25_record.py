"""shop25: record Stage B's validated cells into data/shop25_rr_964000/ (AGENTS.md "After every training run").

Usage: python scripts/shop25_record.py [--validity VB.json] [--manifest chunks.tsv] [--jobs DIR] [--data-out DIR]

Structured checks only, as shop21_record.py: the validity document must be `shop25_check validity`, stage B, not a test
block, status PASS with all six gates true, deals [964000, 965250]; the manifest's sha256 must be the one it declares;
the results files are the manifest's `done` rows (`<jobs>/<out>/results.json.gz`; `excluded` rows are never read) and
their (path, sha256) set must equal the one the validity document declares. Each chunk must hold exactly its own deals
for the six jobs (LH2RAOa4 and LH2RRAOa4 x shop13c_s1-s3+ov2) and the same thresholds. A cell's chunks are merged
with shop25_check's identity rule (equal after dropping `engine`: B01-B22 ran on the Mac wheel, B23-B26 on the Linux
wheel); identity.json keeps the first chunk's `engine` and lists every chunk's engine under `engine_by_chunk`.
One cell is merged and recorded at a time (`rust_shop_panel.record`) to bound memory. Never overwrites: an existing
--data-out refuses. Stage A (963100-963249) is a diagnostic and is not recorded, as shop21's was not.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
RD = ROOT / "notes" / "decisions" / "rust_port" / "round25"
ENTRY = ("shop25 LH2RRAOa4 (LH2RAOa4 + RR, up to 5 score-checked rerolls at the shop exit in Antes 4-6) vs LH2RAOa4, "
         "shop13c finals, 964000-965249; chunks B01-B22 played on the Mac wheel, B23-B26 on the Linux wheel "
         "(cross-machine identity round25/stageA/ID.json)")
FIRST, N = 964000, 1250
ARMS = ["LH2RAOa4", "LH2RRAOa4"]
AGENTS = [f"shop13c_s{k}+ov2" for k in (1, 2, 3)]
GATES = ["exits", "firing_match", "loophole", "pins", "prefix", "validity"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def refuse(msg: str) -> int:
    print(f"REFUSED {msg}\nrecord: nothing recorded")
    return 1


def drop_engine(identity: dict) -> str:
    return json.dumps({k: v for k, v in identity.items() if k != "engine"}, sort_keys=True)


def merge_cell(chunks: list[tuple[str, Path]], agent: str, arm: str, rsp) -> tuple[dict, dict]:
    """(thresholds, the merged job of one (agent, arm)) over the chunks in deal order. Every list stream is concatenated,
    then rows and per-game streams are put in deal order (stable), as rust_shop_panel.merge_chunks does."""
    th, m, by_chunk = None, None, []
    for name, p in chunks:
        data = json.loads(gzip.decompress(p.read_bytes()))
        start, n = int(data["seed_offset"]), int(data["n"])
        t, results = rsp.check_results_for_record(data, str(p), AGENTS, ARMS, n, start)
        if th is None:
            th = t
        elif t != th:
            raise SystemExit(f"{p}: thresholds {t} differ from the first chunk's {th}")
        (j,) = [r for r in results if (r["agent"], r["arm"]) == (agent, arm)]
        by_chunk.append({"chunk": name, "deals": [start, start + n], "engine": j["identity"].get("engine")})
        if m is None:
            m = {k: (list(v) if isinstance(v, list) else v) for k, v in j.items()}
            m["seconds"] = float(j.get("seconds") or 0.0)
        else:
            if drop_engine(j["identity"]) != drop_engine(m["identity"]):
                raise SystemExit(f"{agent} {arm}: {name} differs in identity beyond the engine")
            for k in ("agent", "arm", "model", "offer_log"):
                if j.get(k) != m.get(k):
                    raise SystemExit(f"{agent} {arm}: {name} has {k} {j.get(k)!r}, first chunk {m.get(k)!r}")
            if set(j) != set(m):
                raise SystemExit(f"{agent} {arm}: {name} keys {sorted(set(j) ^ set(m))} differ from the first chunk")
            for k, v in j.items():
                if isinstance(v, list):
                    m[k] += v
            m["seconds"] += float(j.get("seconds") or 0.0)
        del data, results, j
    order = {x["seed"]: i for i, x in enumerate(sorted(m["rows"], key=lambda x: x["seed"]))}
    m["rows"].sort(key=lambda x: x["seed"])
    for k, v in m.items():
        if isinstance(v, list) and k != "rows":
            v.sort(key=lambda e: order[e["seed"]])
    if [x["seed"] for x in m["rows"]] != list(range(FIRST, FIRST + N)):
        raise SystemExit(f"{agent} {arm}: merged rows do not cover {FIRST}..{FIRST + N - 1} once each")
    m["identity"] = {**m["identity"], "engine_by_chunk": by_chunk}
    return th, m


def recompute_p(per_seed: Path) -> tuple[float, float]:
    """P and its 95% half-width from the recorded per_seed.csv: per deal the mean over copies of RR minus control."""
    import numpy as np
    b = {}
    for r in csv.DictReader(open(per_seed)):
        b[(r["agent"], int(r["seed"]))] = int(r["blinds"])
    d = np.array([np.mean([b[(f"{a}+shop{ARMS[1]}", s)] - b[(f"{a}+shop{ARMS[0]}", s)] for a in AGENTS])
                  for s in range(FIRST, FIRST + N)])
    return float(d.mean()), float(1.96 * d.std(ddof=1) / np.sqrt(len(d)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--validity", default=str(RD / "stageB" / "VB.json"))
    ap.add_argument("--manifest", default=str(RD / "chunks.tsv"))
    ap.add_argument("--jobs", default=str(Path.home() / "personal_projects" / "balatro_rl" / "jobs" / "shop25"))
    ap.add_argument("--data-out", default=str(ROOT / "data" / "shop25_rr_964000"))
    a = ap.parse_args()
    V = json.loads(Path(a.validity).read_text())
    if V.get("tool") != "shop25_check validity" or V.get("stage") != "B" or V.get("test_block") is not False:
        return refuse(f"validity document is not a Stage B production validity (tool {V.get('tool')}, stage {V.get('stage')})")
    gates = V.get("gates") or {}
    if V.get("status") != "PASS" or sorted(gates) != GATES or not all(v is True for v in gates.values()):
        return refuse(f"validity status {V.get('status')}, gates {gates}")
    if list(V.get("seeds") or []) != [FIRST, FIRST + N]:
        return refuse(f"validity deals {V.get('seeds')} != [{FIRST}, {FIRST + N}]")
    mp = Path(a.manifest)
    if list((V.get("manifest") or {}).values()) != [sha(mp)]:
        return refuse(f"manifest sha256 {sha(mp)[:16]} is not the one validity declares ({V.get('manifest')})")
    rows = list(csv.DictReader(open(mp), delimiter="\t"))
    done = sorted((r for r in rows if r["status"] == "done"), key=lambda r: int(r["start"]))
    if any(r["status"] not in ("done", "excluded") for r in rows) or len(done) != 26:
        return refuse(f"manifest: {len(done)} done rows, statuses {sorted({r['status'] for r in rows})}")
    chunks = [(r["chunk"], Path(a.jobs) / r["out"] / "results.json.gz") for r in done]
    digests = {str(p): sha(p) for _, p in chunks}
    declared = {r["path"]: r["sha256"] for r in V.get("results") or []}
    if digests != declared:
        return refuse(f"results (path, sha256) set differs from validity's: {sorted(set(digests.items()) ^ set(declared.items()))[:4]}")
    out = Path(a.data_out)
    if out.exists():
        return refuse(f"{out} exists; recording never overwrites")
    import rust_shop_panel as rsp
    for agent in AGENTS:
        for arm in ARMS:
            th, cell = merge_cell(chunks, agent, arm, rsp)
            rsp.record([cell], th, ENTRY, out=out, export_a=False)
            print(f"recorded {agent} {arm}: {len(cell['rows'])} games, {sum(x['blinds'] for x in cell['rows'])} blinds")
            del cell
    for d in sorted((out / "shop_baseline").iterdir()):
        b = d / "blinds.csv"
        b.with_suffix(".csv.gz").write_bytes(gzip.compress(b.read_bytes(), mtime=0))
        b.unlink()
    if {str(p): sha(p) for _, p in chunks} != digests:
        print("ERROR a results file changed while recording")
        return 1
    p, hw = recompute_p(out / "per_seed.csv")
    print(f"P from per_seed.csv: {p:+.4f} +/- {hw:.4f} (CI {p - hw:+.6f} to {p + hw:+.6f})")
    print(f"recorded 6 cells into {out}; 26 results files unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
