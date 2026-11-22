"""Round 30 Stage F, F1 pre-read block check (facts_plan.md section 2, F1 "Blocks"; build_brief_trackD.md step 1).

Confirms that a candidate block is unplayed and unreserved on both machines before any voucher list is generated:
no data, run folder, archive or campaign-log row names a deal in it as played or reserved. Three sources:

1. committed text of every local and remote-tracking ref (`git grep`, all text files, csv and json included; the
   round29/facts/data_facts.py Q7d method without its exclusions);
2. `scripts/round30_block_scan.py` output for the Linux box (the home checkout, ~/balatro_backup, systemd user units,
   and every T3 worktree's untracked, ignored and modified files) and for the Mac (the home, ~/balatro_backup, ~/jru);
3. the code guards (`*_BLOCKS`, `RESERVED`, ... in scripts/*.py) and handoff.md ranges, through the range rule.

Every hit is classified by the rules in CLASSES (first match wins); a hit no rule explains is `unexplained` and fails
the block, as does any unreadable file. Writes block_check.json and block_check.out under
notes/decisions/rust_port/round30/facts/.

    python scripts/round30_block_check.py --lo 983000 --hi 985999 --linux JSON --mac JSON
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = Path("~/personal_projects/balatro_rl").expanduser()
OUT = ROOT / "notes" / "decisions" / "rust_port" / "round30" / "facts"
sys.path.insert(0, str(ROOT / "scripts"))
import round30_block_scan as bs  # noqa: E402

# (class, explanation, predicate on a hit). A hit is {path, kind, value, context, host}.
CLASSES: list[tuple[str, str, object]] = []


def rule(name: str, why: str):
    def deco(f):
        CLASSES.append((name, why, f))
        return f
    return deco


R30 = re.compile(r"(notes/decisions/rust_port/round30/|notes/decisions/rust_port/advisor/round30_|scripts/round30_|"
                 r"tests/test_round30)")


@rule("round30_candidate", "Round 30's own notes, briefs, council files and Track D code naming the block as the "
      "candidate (the plan records it unreserved; the DC plan reserves it at its freeze)")
def _r30(h):
    return bool(R30.search(h["path"])) or ("candidate block 983000-985999" in h["context"] and
                                           h["path"].endswith("jackdaw_rust_upgrade_campaign.tsv"))


FREE_WORDS = ("Free block", "free block", " free", "**free**", "no mention", "numbers in text", "rescan", "cands", "Candidates", "candidate", "unseen", "Unseen",
              "no earlier game", "reserved or spent by others")


@rule("free_block_scan", "an earlier free-block scan, unseen-block list or search space that names a wider range as "
      "free or searched, not as played or reserved (Round 28/29 data facts Q7d, the Round 29 freeze rows, shop26 "
      "Stage C process facts)")
def _free(h):
    return h["kind"] == "range" and h["path"].endswith((".md", ".out", ".py", ".tsv", ".html")) and \
        any(w in h["context"] for w in FREE_WORDS)


N_OF = re.compile(r'(?:"n":\s*|--seeds\s+|seeds=)([0-9]+)')
GIT_TEXT: dict[tuple[str, str], str] = {}


def offset_n(h: dict) -> int | None:
    """The game count that goes with a seed offset: from the hit's context, or for a committed file from up to 300
    characters after the offset in the file itself (a command split over two lines)."""
    m = N_OF.search(h["context"])
    if m:
        return int(m.group(1))
    if h.get("host") == "git":
        key = (h["refs"][0], h["path"])
        if key not in GIT_TEXT:
            GIT_TEXT[key] = subprocess.run(["git", "-C", str(HOME), "show", f"{key[0]}:{key[1]}"], capture_output=True,
                                           text=True, errors="replace").stdout
        ns = []
        for mo in re.finditer(rf"seed[_-]offset[\"']?\s*[:=]?\s*{h['value']}(?![0-9])", GIT_TEXT[key]):
            m = N_OF.search(GIT_TEXT[key][mo.end():mo.end() + 300])
            if m is None:
                return None
            ns.append(int(m.group(1)))
        return max(ns) if ns else None
    return None


@rule("offset_short", "a seed offset whose game count (`n` in a results file, `--seeds` on a command line) ends "
      "before the block")
def _offset(h):
    if h["kind"] != "offset":
        return False
    n = offset_n(h)
    return n is not None and int(h["value"]) + n - 1 < LO


@rule("byte_count", "a file size: `bytes` in a finalized.json, or the bytes column of a disk manifest")
def _bytes(h):
    v, c = h["value"], h["context"]
    return h["kind"] == "number" and (f'"bytes": {v}' in c or re.search(rf"\t{v}\t[0-9a-f]{{16,}}", c) is not None)


@rule("step_count", "a training step or timestep count (`total_steps`, `num_timesteps`, or a multiple of the 2,048-step "
      "PPO rollout in training logs, curves or the results dashboard), not a deal")
def _steps(h):
    v, c = h["value"], h["context"]
    if h["kind"] != "number":
        return False
    if re.search(rf'"(total_steps|num_timesteps|timesteps)":\s*{v}\b', c):
        return True
    return int(v) % 2048 == 0 and re.search(
        r"(training_curves|results_dashboard|\.log$|runs_run|/logs/|monitor|progress\.csv|tfevents)", h["path"]) is not None


@rule("deckvalue_scores", "score totals in the stage0 deck-value probe outputs (lists of hand scores), not deals")
def _deck(h):
    return "stage0/deckvalue/" in h["path"] and h["kind"] in ("number", "range")


@rule("third_party", "third-party library source inside a Python setup (.venvs/, site-packages/): unicode tables "
      "and sympy constants")
def _lib(h):
    return "/site-packages/" in h["path"] or "/.venvs/" in h["path"]


@rule("stream_offset_field", "an `s_off` stream-offset field in the old stage3 player logs, whose file and rows name "
      "a deal in 790000-799999")
def _soff(h):
    return h["kind"] == "number" and f'"s_off": {h["value"]}' in h["context"] and \
        re.search(r"/s79[0-9]{4}\.jsonl(\.gz)?$", h["path"]) is not None


LO = 0


def classify(h: dict) -> tuple[str, str]:
    for name, why, f in CLASSES:
        if f(h):
            return name, why
    return "unexplained", ""


def refs_scan(lo: int, hi: int) -> tuple[list[dict], list[str]]:
    """git grep over every local and remote-tracking ref; lines matched by the scanner's number, range and offset
    rules, aggregated by (path, kind, value) with the refs that hold them."""
    refs = subprocess.run(["git", "-C", str(HOME), "for-each-ref", "--format=%(refname:short)", "refs/heads",
                           "refs/remotes"], capture_output=True, text=True, check=True).stdout.split()
    refs = [r for r in refs if not r.endswith("/HEAD") and r != "origin"]
    prefixes = sorted({str(x)[:3] for x in range(lo, hi + 1)})
    if len(str(lo)) != 6 or len(str(hi)) != 6:
        raise SystemExit("refs_scan takes 6-digit bounds")
    pat_sets = ([rf"({'|'.join(prefixes)})[0-9]{{3}}"],      # prefilter; scan_buf applies the exact bounds
                [r"9[0-9]{5}[[:space:]]*(-|–|to|,|\.\.)[[:space:]]*9[0-9]{5}", r"seed[_-]offset"])
    agg: dict[tuple, dict] = {}
    for ref, pats in ((r, p) for r in refs for p in pat_sets):
        res = subprocess.run(["git", "-C", str(HOME), "grep", "-I", "-E", *[x for q in pats for x in ("-e", q)], ref,
                              "--", "."], capture_output=True)
        if res.returncode not in (0, 1):
            raise SystemExit(f"git grep {ref} failed: {res.stderr[:200]!r}")
        for line in res.stdout.split(b"\n"):
            if not line:
                continue
            _, path, text = line.split(b":", 2)
            path = path.decode("utf-8", "replace")

            def add(p, kind, value, context, ref=ref):
                k = (p, kind, value)
                if k not in agg:
                    agg[k] = {"host": "git", "path": p, "kind": kind, "value": value, "count": 0,
                              "context": context(), "refs": set()}
                agg[k]["count"] += 1
                agg[k]["refs"].add(ref)
            bs.scan_buf(text, lo, hi, lambda _p, kind, value, ctx: add(path, kind, value, ctx))
            for m in bs.PATHNUM.finditer(path):
                if lo <= int(m.group(1)) <= hi:
                    add(path, "path", m.group(1), lambda: path)
    hits = []
    for h in agg.values():
        h["refs"] = sorted(h["refs"])
        hits.append(h)
    return hits, refs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lo", type=int, required=True)
    ap.add_argument("--hi", type=int, required=True)
    ap.add_argument("--linux", required=True)
    ap.add_argument("--mac", required=True)
    a = ap.parse_args()
    global LO
    LO = a.lo
    hits, refs = refs_scan(a.lo, a.hi)
    scans = {}
    for host, p in (("linux", a.linux), ("mac", a.mac)):
        d = json.loads(Path(p).read_text())
        if (d["lo"], d["hi"]) != (a.lo, a.hi):
            raise SystemExit(f"{p}: scanned {d['lo']}-{d['hi']}, not {a.lo}-{a.hi}")
        scans[host] = {"host": d["host"], "roots": d["roots"], "errors": d["errors"], "hits": len(d["hits"])}
        hits += [{**h, "host": host} for h in d["hits"]]
    by_class = collections.Counter()
    unexplained = []
    for h in hits:
        h["class"], _ = classify(h)
        by_class[h["class"]] += 1
        if h["class"] == "unexplained":
            unexplained.append(h)
    resolved = json.loads((OUT / "block_check_resolved.json").read_text())["resolved"]
    errors = [e for s in scans.values() for e in s["errors"]
              if not (e["path"] in resolved and resolved[e["path"]]["block_hits"] == 0)]
    resolved_used = [e["path"] for s in scans.values() for e in s["errors"] if e["path"] in resolved]
    verdict = "PASS" if not unexplained and not errors else "FAIL"
    doc = {"block": f"{a.lo}-{a.hi}", "verdict": verdict, "refs_searched": len(refs), "scans": scans,
           "classes": {n: w for n, w, _ in CLASSES}, "hits_by_class": dict(by_class),
           "unexplained": unexplained, "unreadable": errors, "unreadable_resolved": resolved_used,
           "hits": sorted(({k: v for k, v in h.items() if k != "context"} for h in hits),
                          key=lambda h: (h["class"], h["host"], h["path"], h["kind"], h["value"]))}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "block_check.json").write_text(json.dumps(doc, indent=1) + "\n")
    lines = [f"Round 30 F1 pre-read block check, block {a.lo}-{a.hi}: {verdict}",
             f"refs searched: {len(refs)} (local heads and remote-tracking, all text files)"]
    for host, s in scans.items():
        for r, v in s["roots"].items():
            lines.append(f"{host} ({s['host']}) {r}: {v['files']} files, {v['bytes'] / 1e9:.2f} GB read"
                         f"{'' if v['exists'] else ' (missing)'}")
        lines.append(f"{host}: unreadable files {len(s['errors'])} "
                     f"({sum(e['path'] in resolved for e in s['errors'])} resolved in block_check_resolved.json)")
    lines.append("hits by class: " + ", ".join(f"{k} {v}" for k, v in sorted(by_class.items())))
    for n, w, _ in CLASSES:
        sample = sorted({(h["host"], h["path"], h["kind"], h["value"]) for h in hits if h["class"] == n})
        lines.append(f"  {n}: {w}; {len(sample)} distinct (host, path, kind, value)")
        for s in sample[:12]:
            lines.append(f"      {s[0]} {s[1]} {s[2]} {s[3]}")
        if len(sample) > 12:
            lines.append(f"      ... {len(sample) - 12} more in block_check.json")
    for h in unexplained:
        lines.append(f"  UNEXPLAINED {h['host']} {h['path']} {h['kind']} {h['value']}: {h['context'][:200]!r}")
    for e in errors:
        lines.append(f"  UNREADABLE {e['path']}: {e['error']}")
    (OUT / "block_check.out").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
