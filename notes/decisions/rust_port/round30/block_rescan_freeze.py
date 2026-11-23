"""Round 30 freeze-time rescan of 983000-985999 (round30_plan.md v4 section 8.1; rescan_brief.md).

Reruns Track D's step 1 block check unchanged (scripts/round30_block_check.py on fresh round30_block_scan.py outputs)
and adds two things it does not do:

1. Named classes for hits that are new since Track D, appended to its CLASSES (EXTRA below; each has a reason).
   Track D's own outputs (facts/block_check.*) are not touched: the check writes to a scratch folder.
2. A line-level pass. The scanner keeps one context per (path, kind, value), so a new mention in a file Track D
   already hit adds no new key. This pass lists every matching line added since CUTOFF:
   - committed text: lines added on each local and remote-tracking ref since its last first-parent commit before
     CUTOFF (`git diff BASE REF`);
   - files on disk: every matching line of each hit file modified after CUTOFF (Linux read here, Mac over ssh).
   Each line is classified by the same rules (first match wins), and the readout lists all of them.

    python notes/decisions/rust_port/round30/block_rescan_freeze.py --linux linux.json --mac mac.json \
        [--times times.json]

Writes facts/block_rescan_freeze.json and facts/block_rescan_freeze.out. Read-only everywhere else.
"""
from __future__ import annotations

import collections
import argparse
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
FACTS = ROOT / "notes" / "decisions" / "rust_port" / "round30" / "facts"
sys.path.insert(0, str(ROOT / "scripts"))
import round30_block_check as bc  # noqa: E402
import round30_block_scan as bs  # noqa: E402

LO, HI = 983000, 985999
CUTOFF = "2026-11-22T12:00:00Z"   # 10 hours before Track D's scans started (22:01Z); a wide margin on purpose
CUTOFF_EPOCH = 1795348800          # the same instant as a Unix time
TRACKD = FACTS / "block_check.json"
TRACKD_SCAN_DIR = "/home/lostcase/.t3/worktrees/balatro_rl/round30-trackD/jobs/round30_trackD/block_scan/"
RESCAN_JOBS = str(ROOT / "jobs" / "round30_rescan") + "/"

# ---- named classes for new hits (appended after Track D's, so Track D's rules still win where they match) ----
EXTRA = []


def extra(name: str, why: str):
    def deco(f):
        EXTRA.append((name, why, f))
        return f
    return deco


@extra("trackD_scan_output", "Track D's own block-scan outputs (linux.json, mac.json, probe_*.json, check.log) in the "
       "round30-trackD worktree's ignored jobs folder: they quote every hit Track D found, so they repeat old hits")
def _trackd_out(h):
    return h["path"].startswith(TRACKD_SCAN_DIR)


@extra("rescan_own_output", "this rescan's own raw scan outputs (linux.json, mac.json, times.json) in the ignored "
       "jobs/round30_rescan/ folder of its worktree; seen only by the delta scan")
def _own(h):
    return h["path"].startswith(RESCAN_JOBS)


@extra("round30_plan", "the frozen Round 30 DC plan (round30_plan.md v4), which reserves 983000-985999 for Round 30's "
       "Stage B; Track D's R30 pattern misses it because it sits outside round30/")
def _plan(h):
    return h["path"].endswith("notes/decisions/rust_port/round30_plan.md")


SHARED_NOTES = ("notes/decisions/handoff.md", "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
                "site/lab_notebook.html", "notes/decisions/rust_port/shop26/stageC_prereg.md")


@extra("round30_shared_note", "a line in a shared note (handoff, campaign log, lab notebook, shop26 Stage C draft) "
       "that names Round 30 itself as the block's holder or user: the freeze reservation, Track D's result, entry 69, "
       "Stage C holding the block out for Round 30")
def _shared(h):
    return h["path"].endswith(SHARED_NOTES) and re.search(r"Round 30|round30|R30", h["context"]) is not None


@extra("round30_build_guard", "the Round 30 build's code reservation (plan section 10, build_brief.md item 1): "
       "ROUND30_RESERVED, the Stage B schedule check and its tests in rust_scripted_shop.py / rust_shop_panel.py, and "
       "boss_list.py's pinned no-play boss list path for 983000-985999 (plan sections 6 and 11; built without playing a "
       "hand), held only by Round 30 branches (t3/round30-shop-build); check_deal refuses deals, it is not a game")
def _guard(h):
    return h["host"] == "git" and h["path"] in ("scripts/rust_scripted_shop.py", "scripts/rust_shop_panel.py", "scripts/boss_list.py") and \
        bool(h.get("refs")) and all("round30" in r for r in h["refs"])


# Lines read by hand: a shared-note line that names the block without the words "Round 30" in the same line.
# (path suffix, a substring of the line) -> why it is Round 30's own text.
HAND = {
    ("notes/decisions/handoff.md", "Candidate block **983000-985999** unplayed and unreserved"):
        "Track D's PASS, in the handoff's 'Round 30 (DC) Stage F DONE' section (08:05 SGT)",
    ("notes/decisions/handoff.md", "Stage B on offered deals of 983000-985999"):
        "the frozen DC plan's Stage B, in the handoff's current 'Round 30 (DC) plan FROZEN' section",
    ("notes/decisions/handoff.md", "**Freeze-time rescan** of 983000-985999"):
        "next step 1 of the current Round 30 section: this rescan",
    ("site/lab_notebook.html", "printed the Ante 1 voucher of deal 983000"):
        "entry 69 (round30-dc-facts) disclosure: Track D's prototype read one F1 list cell early (trackD_log.tsv row 2)",
    ("site/lab_notebook.html", "unplayed candidate deals 983000&ndash;985999"):
        "entry 69 (round30-dc-facts), Track D F1 summary: the voucher list of the unplayed block",
}


@extra("hand_listed", "a line read by hand and listed in HAND with its reason (Round 30 text whose own line does not "
       "say 'Round 30')")
def _hand(h):
    return any(h["path"].endswith(p) and s in h["context"] for (p, s) in HAND)


def _classes():
    return bc.CLASSES + EXTRA


def classify(h: dict) -> str:
    for name, _why, f in _classes():
        if f(h):
            return name
    return "unexplained"


# ---- step 1: Track D's check, unchanged, with output redirected and contexts captured ----
def run_check(linux: str, mac: str) -> tuple[dict, list[dict], str]:
    captured: list[dict] = []
    orig = bc.classify

    def cl(h):
        r = orig(h)
        captured.append({**h, "class": r[0]})
        return r
    bc.CLASSES[:] = _classes()
    bc.classify = cl
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(FACTS / "block_check_resolved.json", tmp)
        bc.OUT = Path(tmp)
        argv, sys.argv = sys.argv, ["round30_block_check.py", "--lo", str(LO), "--hi", str(HI), "--linux", linux,
                                    "--mac", mac]
        try:
            bc.main()
        finally:
            sys.argv = argv
        doc = json.loads((Path(tmp) / "block_check.json").read_text())
        out = (Path(tmp) / "block_check.out").read_text()
    return doc, captured, out


def key(h: dict) -> tuple:
    return h["host"], h["path"], h["kind"], h["value"]


# ---- step 2: line-level pass ----
def line_hits(text: bytes) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    bs.scan_buf(text, LO, HI, lambda _p, kind, value, _c: found.append((kind, value)))
    return sorted(set(found))


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(bc.HOME), *args], capture_output=True, text=True, check=True,
                          errors="replace").stdout


def committed_lines() -> tuple[list[dict], dict]:
    refs = [r for r in git("for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes").split()
            if not r.endswith("/HEAD") and r != "origin"]
    agg: dict[tuple, dict] = {}
    moved = {}
    for ref in refs:
        tip = git("rev-parse", ref).strip()
        base = git("rev-list", "-1", "--first-parent", f"--before={CUTOFF}", ref).strip()
        if base == tip:
            continue
        moved[ref] = {"base": base[:12], "tip": tip[:12]}
        path = None
        for ln in git("diff", "-U0", "--no-color", "--no-renames", base or "4b825dc642cb6eb9a060e54bf8d69288fbee4904",
                      ref, "--").split("\n"):
            if ln.startswith("+++ "):
                path = ln[6:] if ln.startswith("+++ b/") else None
            elif ln.startswith("+") and path:
                hs = line_hits(ln[1:].encode())
                if hs:
                    k = (path, ln[1:])
                    agg.setdefault(k, {"source": "git", "path": path, "line": ln[1:], "hits": hs, "refs": set()})
                    agg[k]["refs"].add(ref)
    out = []
    for v in agg.values():
        v["refs"] = sorted(v["refs"])
        out.append(v)
    return out, moved


MAC_READER = r'''
import gzip, json, os, re, sys
PAT = re.compile(rb"98[345][0-9]{3}|9[0-9]{5}\s*(?:-|\xe2\x80\x93|to|,|\.\.)\s*9[0-9]{5}|seed[_-]offset")
res = {}
for p in json.loads(sys.stdin.readline()):
    try:
        st = os.stat(p)
        if st.st_mtime <= CUTOFF_EPOCH:
            res[p] = {"mtime": st.st_mtime, "lines": None}
            continue
        op = gzip.open if p.endswith(".gz") else open
        with op(p, "rb") as f:
            res[p] = {"mtime": st.st_mtime, "lines": [l.decode("utf-8", "replace") for l in f if PAT.search(l)]}
    except Exception as e:
        res[p] = {"error": repr(e)[:200]}
print(json.dumps(res))
'''


def read_local(paths: list[str]) -> dict:
    code = MAC_READER.replace("CUTOFF_EPOCH", str(CUTOFF_EPOCH))
    r = subprocess.run([sys.executable, "-I", "-c", code], input=json.dumps(paths) + "\n", capture_output=True,
                       text=True, check=True)
    return json.loads(r.stdout)


def disk_lines(captured: list[dict]) -> tuple[list[dict], dict]:
    out: list[dict] = []
    stats = {}
    for host, reader in (("linux", read_local), ("mac", read_mac)):
        paths = sorted({h["path"] for h in captured if h["host"] == host and h["kind"] != "path"})
        got = reader(paths)
        recent = {p: v for p, v in got.items() if v.get("lines") is not None}
        errs = {p: v["error"] for p, v in got.items() if "error" in v}
        stats[host] = {"hit_files": len(paths), "modified_after_cutoff": len(recent), "errors": errs}
        for p, v in recent.items():
            for ln in v["lines"]:
                hs = line_hits(ln.encode())
                if hs:
                    out.append({"source": host, "path": p, "line": ln.rstrip("\n"), "hits": hs,
                                "mtime": v["mtime"]})
    return out, stats


def read_mac(paths: list[str]) -> dict:
    """Send the reader and the path list over one ssh stdin: the program first, then a marker, then the JSON."""
    code = MAC_READER.replace("CUTOFF_EPOCH", str(CUTOFF_EPOCH))
    wrapper = ("import sys\nsrc = sys.stdin.readline()\nexec(compile(__import__('json').loads(src), 'reader', 'exec'))\n")
    payload = json.dumps(code) + "\n" + json.dumps(paths) + "\n"
    r = subprocess.run(["ssh", "mac", f"cd /tmp && python3 -I -c {sh_quote(wrapper)}"], input=payload,
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def sh_quote(s: str) -> str:
    return "'" + s.replace("'", "'\"'\"'") + "'"


def classify_line(rec: dict) -> str:
    """A line's class: the class of each of its hits by the same rules, 'unexplained' if any hit is unexplained."""
    host = "git" if rec["source"] == "git" else rec["source"]
    names = set()
    for kind, value in rec["hits"]:
        h = {"host": host, "path": rec["path"], "kind": kind, "value": value, "context": rec["line"]}
        if host == "git":
            h["refs"] = rec["refs"]
        names.add(classify(h))
    if "unexplained" in names:
        return "unexplained"
    return "+".join(sorted(names))


CAP = 100


def capped(recs: list[dict], host_key: str) -> list[dict]:
    """Keep every record of a (class, host, path) group of at most CAP; of a bigger group, the first 5 and a marker."""
    groups = collections.defaultdict(list)
    for r in recs:
        groups[(r["class"], r[host_key], r["path"])].append(r)
    out = []
    for (cls, host, path), rs in groups.items():
        out += rs if len(rs) <= CAP else rs[:5] + [{"class": cls, host_key: host, "path": path, "omitted": len(rs) - 5}]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--linux", required=True)
    ap.add_argument("--mac", required=True)
    ap.add_argument("--times", default=None, help="JSON of run times (list built, scan start and end) to record")
    ap.add_argument("--delta", default=None, help="round30_block_scan.py output for Linux files that appeared or "
                    "changed after the main scans started (new worktree paths, files newer than the scan start)")
    ap.add_argument("--delta-note", default="", help="how the delta list was built, recorded verbatim")
    a = ap.parse_args()
    bc.LO = LO
    check_doc, captured, check_out = run_check(a.linux, a.mac)
    trackd = json.loads(TRACKD.read_text())
    old = {(h["host"], h["path"], h["kind"], h["value"]) for h in trackd["hits"]}
    new_keys = sorted((h for h in captured if key(h) not in old), key=lambda h: (h["class"], key(h)))
    gone = sorted(old - {key(h) for h in captured})

    lines, moved = committed_lines()
    dl, disk_stats = disk_lines(captured)
    lines += dl
    for rec in lines:
        rec["class"] = classify_line(rec)
    lines.sort(key=lambda r: (r["class"], r["source"], r["path"], r["line"]))
    line_unexplained = [r for r in lines if r["class"] == "unexplained"]

    delta = None
    if a.delta:
        dd = json.loads(Path(a.delta).read_text())
        dh = [{**h, "host": "linux", "class": classify({**h, "host": "linux"})} for h in dd["hits"]]
        delta = {"note": a.delta_note, "roots": dd["roots"], "errors": dd["errors"],
                 "hits_by_class": dict(collections.Counter(h["class"] for h in dh)),
                 "files_by_class": sorted({(h["class"], h["path"]) for h in dh}),
                 "unexplained": [h for h in dh if h["class"] == "unexplained"]}
    delta_bad = bool(delta and (delta["unexplained"] or delta["errors"]))
    verdict = "PASS" if check_doc["verdict"] == "PASS" and not line_unexplained and not delta_bad else "FAIL"
    scans_cmp = {}
    for host in ("linux", "mac"):
        for r, v in check_doc["scans"][host]["roots"].items():
            r0 = r if not r.startswith("files-from:") else next(
                (k for k in trackd["scans"][host]["roots"] if k.startswith("files-from:")), r)
            t = trackd["scans"][host]["roots"].get(r0, {})
            scans_cmp[f"{host} {r}"] = {"files": v["files"], "bytes": v["bytes"], "exists": v["exists"],
                                        "trackD_files": t.get("files"), "trackD_bytes": t.get("bytes")}
    by_class_lines = collections.Counter(r["class"] for r in lines)
    doc = {
        "block": f"{LO}-{HI}", "verdict": verdict, "check_verdict": check_doc["verdict"],
        "times": json.loads(Path(a.times).read_text()) if a.times else None,
        "cutoff": CUTOFF, "refs_searched": check_doc["refs_searched"], "refs_moved_since_cutoff": moved,
        "scans": scans_cmp, "scan_errors": {h: check_doc["scans"][h]["errors"] for h in ("linux", "mac")},
        "unreadable_unresolved": check_doc["unreadable"], "unreadable_resolved": check_doc["unreadable_resolved"],
        "classes": {n: w for n, w, _ in _classes()}, "extra_classes": [n for n, _, _ in EXTRA],
        "hand_list": [{"path": p, "substring": s, "why": w} for (p, s), w in HAND.items()],
        "hits_by_class": check_doc["hits_by_class"], "trackD_hits_by_class": trackd["hits_by_class"],
        "new_keys_by_class": dict(collections.Counter(h["class"] for h in new_keys)),
        "new_keys": capped([{k: h[k] for k in ("class", "host", "path", "kind", "value", "count", "context", "refs")
                             if k in h} for h in new_keys], "host"),
        "trackD_keys_not_found_now": [list(k) for k in gone],
        "disk_line_pass": disk_stats,
        "new_lines_by_class": dict(by_class_lines),
        "new_lines": capped(lines, "source"),
        "delta": delta,
        "cap_note": f"a (class, host, path) group of more than {CAP} keys or lines keeps its first 5 and a count "
                    "(`omitted`); the .out lists the same groups",
    }
    FACTS.joinpath("block_rescan_freeze.json").write_text(json.dumps(doc, indent=1, default=list) + "\n")

    L = [f"Round 30 freeze-time rescan, block {LO}-{HI}: {verdict} "
         f"(Track D check rerun: {check_doc['verdict']}; line-level pass: {len(line_unexplained)} unexplained lines)"]
    if doc["times"]:
        L.append("times (UTC): " + ", ".join(f"{k} {v}" for k, v in doc["times"].items()))
    L.append(f"refs searched {check_doc['refs_searched']} (Track D 63); refs moved since {CUTOFF}: {len(moved)}")
    for k, v in scans_cmp.items():
        L.append(f"{k}: {v['files']} files, {v['bytes'] / 1e9:.2f} GB (Track D {v['trackD_files']} files, "
                 f"{(v['trackD_bytes'] or 0) / 1e9:.2f} GB){'' if v['exists'] else ' MISSING'}")
    for h in ("linux", "mac"):
        L.append(f"{h} unreadable: {[e['path'] for e in check_doc['scans'][h]['errors']]}")
    L.append(f"unreadable after resolution: {len(check_doc['unreadable'])}")
    L.append("hits by class now:     " + ", ".join(f"{k} {v}" for k, v in sorted(check_doc["hits_by_class"].items())))
    L.append("hits by class Track D: " + ", ".join(f"{k} {v}" for k, v in sorted(trackd["hits_by_class"].items())))
    L.append(f"extra named classes: " + "; ".join(f"{n}: {w}" for n, w, _ in EXTRA))
    L.append(f"\nNEW KEYS (host, path, kind, value not in Track D's block_check.json): {len(new_keys)}; by class "
             + ", ".join(f"{k} {v}" for k, v in sorted(doc["new_keys_by_class"].items())))
    kgroups = collections.defaultdict(list)
    for h in new_keys:
        kgroups[(h["class"], h["host"], h["path"])].append(h)
    for (cls, host, path), hs in kgroups.items():
        L.append(f"  [{cls}] {host} {path}: {len(hs)} keys")
        for h in hs[:3]:
            L.append(f"      {h['kind']} {h['value']} x{h['count']} | {h['context'][:200]!r}")
        if len(hs) > 3:
            L.append(f"      ... {len(hs) - 3} more in block_rescan_freeze.json")
    L.append("\nHAND list (lines read by hand):")
    for (p, s), why in HAND.items():
        L.append(f"  {p} | {s!r}: {why}")
    L.append(f"\nTrack D keys not found now: {len(gone)}")
    for k in gone:
        L.append(f"  {' '.join(k)}")
    if delta:
        L.append(f"\nDELTA SCAN: {delta['note']}")
        L.append(f"  files {sum(v['files'] for v in delta['roots'].values())}, errors {len(delta['errors'])}, hits by "
                 "class " + ", ".join(f"{k} {v}" for k, v in sorted(delta["hits_by_class"].items())))
        for cls, path in delta["files_by_class"]:
            L.append(f"  [{cls}] {path}")
        for h in delta["unexplained"]:
            L.append(f"  UNEXPLAINED {h['path']} {h['kind']} {h['value']}: {h['context'][:200]!r}")
    L.append(f"\nLINE-LEVEL PASS: matching lines added since {CUTOFF}: {len(lines)}; by class "
             + ", ".join(f"{k} {v}" for k, v in sorted(by_class_lines.items())))
    for h, s in disk_stats.items():
        L.append(f"  disk {h}: {s['hit_files']} hit files, {s['modified_after_cutoff']} modified after cutoff, "
                 f"errors {len(s['errors'])}")
    groups = collections.defaultdict(list)
    for r in lines:
        groups[(r["class"], r["source"], r["path"])].append(r)
    for (cls, src, path), rs in groups.items():
        L.append(f"  [{cls}] {src} {path}: {len(rs)} lines")
        show = rs if len(rs) <= 40 else rs[:5]
        for r in show:
            hs = ",".join(f"{k}:{v}" for k, v in r["hits"])
            L.append(f"      {hs} | {r['line'][:240]!r}")
        if len(show) < len(rs):
            L.append(f"      ... {len(rs) - len(show)} more in block_rescan_freeze.json")
    FACTS.joinpath("block_rescan_freeze.out").write_text("\n".join(L) + "\n\n--- Track D check output (rerun) ---\n"
                                                         + check_out)
    print("\n".join(L[:30]))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
