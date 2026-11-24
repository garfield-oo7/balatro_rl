"""Fix brief F: a PREVIEW of the Phase 1 result from the Linux copy of the production output. Not a Phase 1 result.

The driver (`round32_phase1.py`) refuses the Linux copy, because the run's bound host ledger (on the Mac) holds its
launch rows; that check stays. This preview runs the driver's own computation (`round32_phase1.run` steps 2-4: the
pinned labels, documents and conversion table, `rule_acceptance`, `load_game`, `phase1_table`, `phase1_estimates`,
`readouts`, `rule_summary`) on the accepted games read from the copy, every file checked first against
`phase1_mac.SHA256SUMS` and each line against its acceptance record. It skips the snapshot adapter, the coverage
recheck and the digest bindings. Its job is to show what the fix changes before the coordinator runs the driver on the
Mac; at the base head it must reproduce the published v1 `rules`, `table`, `estimates` and `readouts` exactly.

Usage: preview.py OUT SUMS RESULT.json   (writes {"preview": true, "code_head", "rules", "table", "estimates", "readouts"})
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "scripts"))

import round32_phase1 as P  # noqa: E402
import round32_rules as R  # noqa: E402


@dataclass(frozen=True)
class _Game:
    line: dict
    capture_dir: Path
    coverage: dict


@dataclass(frozen=True)
class _Snap:
    games: dict


def accepted(out: Path, sums: Path) -> dict:
    base = sums.parent
    want = {name: h for h, name in (ln.split(None, 1) for ln in sums.read_text().splitlines() if ln.strip())}

    def read(p: Path) -> bytes:
        raw = p.read_bytes()
        if hashlib.sha256(raw).hexdigest() != want[str(p.relative_to(base))]:
            raise SystemExit(f"{p}: not the copied production file")
        return raw
    games = {}
    for ln in read(out / "ledger.jsonl").decode().splitlines():
        r = json.loads(ln)
        if r.get("status") != "pass":
            continue
        raw = read(out / "ckpt" / Path(r["file"]).name)
        if hashlib.sha256(raw).hexdigest() != r["sha256"]:
            raise SystemExit(f"{r['file']}: not the accepted line")
        line = json.loads(raw)
        for part, d in line["round32"]["parts"].items():
            if part != "hidden" and hashlib.sha256(read(out / "capture" / d["file"])).hexdigest() != d["sha256"]:
                raise SystemExit(f"{d['file']}: not the line's part")
        cov = json.loads(read(out / r["coverage"]["file"]))
        if cov["record_sha256"] != r["sha256"] or [cov["copy"], cov["deal"]] != [r["copy"], r["deal"]]:
            raise SystemExit(f"{r['coverage']['file']}: not this line's receipt")
        games[(r["copy"], r["deal"])] = _Game(line, out / "capture", {f: not v for f, v in cov["fields"].items()})
    return games


def main(argv) -> int:
    out, sums, dest = Path(argv[0]).expanduser(), Path(argv[1]).expanduser(), Path(argv[2])
    snap = _Snap(accepted(out, sums))
    labs, _ = P.sample_labels()
    P.doc_digests(P.DOCS, P.PINS)
    conv = R.conversion_table(R.world_outcomes())
    coverage = {k: g.coverage for k, g in snap.games.items()}
    acc = {t: R.rule_acceptance(t, coverage, labs) for t in P.TARGETS}
    usable = {k for t in P.TARGETS for k in acc[t].weights} | {k for t in R.RULES if acc[t].archive
                                                              for k in acc[t].archive.weights}
    games = []
    for k in sorted(usable & set(snap.games)):
        g = R.load_game(snap.games[k].line, snap.games[k].capture_dir, labs[k])
        g["label"], g["coverage"] = labs[k], dict(snap.games[k].coverage)
        games.append(g)
    ro = R.readouts(games, acc["readouts"])
    ro.pop("all", None)
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    res = {"preview": True, "code_head": head, "games": len(snap.games), "loaded": len(games),
           "rules": {t: P.rule_summary(t, acc[t], snap) for t in P.TARGETS},
           "table": R.phase1_table(games, acc.__getitem__, conv),
           "estimates": R.phase1_estimates(games, acc.__getitem__, conv), "readouts": ro}
    dest.write_text(json.dumps(json.loads(P.canonical(res)), indent=1, sort_keys=True))
    print(json.dumps({"written": str(dest), "games": res["games"], "loaded": res["loaded"], "head": head}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
