"""Builder B's step 8-9 data (players_py.py output): counts, the seed check, sha256 per file. `MANIFEST.json` (steps
1-3, builder A extends it) is not touched; this writes its own `MANIFEST_B.json`.

Reads ROOT/stage3_players/<tag>/s<seed>.{jsonl.gz,npz} (default ROOT /tmp/jru). Every record seed, every snapshot's
`run.seed` and `rng.seed`, every CLI chunk seed and the evalfix generator seed must lie in builder B's sub-block
793001-793999 (decision 9) and outside the panel (100000-100299) and the pilot (200000-200029).
Usage: manifest_b.py OUT.json [ROOT] [--control]   (--control plants a panel seed in memory; the check must fail)"""
from __future__ import annotations

import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

BLOCK = (793001, 793999)
SUB = {"look": "793001-793008 lookahead + C (2.2 node records)",
       "look_nodefix": "793051-793056 look with Blue Joker and a cut deck (short node hands)", "cli_greedy": "793101-793130",
       "cli_greedy-discard": "793201-793230", "cli_menu-argmax": "793301-793310",
       "cli_lookahead": "793401-793406 (2 chunks)", "cli_greedy-discard_evalfix": "793501-793510",
       "shop_plain": "793601-793610", "shop_stickers": "793611-793614", "shop_credit": "793615-793618",
       "shop_perframe": "793619-793622", "shop_aura": "793623-793630", "shop_packs": "793631-793636",
       "evalfix": "793900 (numpy generator seed)", "tests": "793701-793799 native Rust games in the tests"}


def seed_ok(s) -> bool:
    try:
        s = int(str(s))
    except ValueError:
        return False
    return BLOCK[0] <= s <= BLOCK[1] and not (100000 <= s <= 100299 or 200000 <= s <= 200029)


def lines(p):
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def main():
    out = Path(sys.argv[1])
    root = Path(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else Path("/tmp/jru")
    control = "--control" in sys.argv
    base = root / "stage3_players"
    counts: dict = defaultdict(Counter)
    bad: list = []
    files = {}
    for tag_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        tag = tag_dir.name
        c = counts[tag]
        for f in sorted(tag_dir.iterdir()):
            files[str(f.relative_to(root))] = hashlib.sha256(f.read_bytes()).hexdigest()
            if f.suffix == ".npz":
                z = np.load(f)
                c["trace_ints"] += int(z["S"].size)
                continue
            c["games"] += 1
            for r in lines(f):
                seeds = [r.get("seed")]
                if "snap" in r:
                    seeds += [r["snap"]["run"]["seed"], r["snap"]["rng"]["seed"]]
                seeds += list(r.get("chunk") or [])
                if control and c["games"] == 1 and r["kind"] == "end":
                    seeds.append(100001)
                for s in seeds:
                    if not seed_ok(s):
                        bad.append((str(f.name), r["kind"], s))
                k = r["kind"]
                c[f"rec_{k}"] += 1
                if k == "hand":
                    c["searched"] += int(r.get("last_options") is not None)
                    c["evals"] += len(r["evals"])
                    c["discards"] += int(r["table"][r["decision"]][0] == 1)
                elif k == "shop":
                    c[f"phase_{r['phase']}"] += 1
                    c["rows"] += sum(1 for row in r["rows"] if row[61] == 1.0)
                    pack = r["snap"].get("pack") or {}
                    if r["phase"] == "pack_opening" and pack:
                        c[f"pack_{pack.get('kind')}"] += 1
                    c["consumable_rows"] += len(r["block"])
                    c["per_frame_cards"] += len(r["per_frame"])
                elif k == "end" and "row" in r:
                    c["blinds"] += int(r["row"].get("blinds", 0))
    for tag, c in counts.items():
        if tag in ("look", "cli_lookahead", "look_nodefix"):
            S = np.concatenate([np.load(p)["S"] for p in sorted((base / tag).glob("*.npz"))])
            c["best_play_calls"] = int(count_code(S, 2))
    m = {"block": BLOCK, "sub_ranges": SUB, "counts": {k: dict(v) for k, v in counts.items()},
         "seed_check": {"bad": bad[:20], "n_bad": len(bad)}, "files": files}
    if not control:
        out.write_text(json.dumps(m, indent=1, sort_keys=True))
    print(json.dumps({"tags": {k: dict(v) for k, v in counts.items()}, "n_bad": len(bad), "files": len(files)}, indent=1))
    sys.exit(1 if bad else 0)


def count_code(S: np.ndarray, code: int) -> int:
    i, n = 0, 0
    S = S.tolist()
    while i < len(S):
        n += int(S[i] == code)
        i += 2 + S[i + 1]
    return n


if __name__ == "__main__":
    main()
