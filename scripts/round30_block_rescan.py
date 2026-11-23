"""Round 30 block rescan of any block (code review r3 fix; round30_plan.md v4 7.6 (ii) as amended by A1): Track D's step 1
check for the second Stage B block 953000-955999, with the freeze-time rescan's reviewed classes and Round 30's own
held-block references named.

Runs scripts/round30_block_check.py unchanged on round30_block_scan.py outputs of --lo..--hi, with named classes appended
after its CLASSES (Track D's rules still win where they match):
1. the freeze-time rescan's classes (round30/block_rescan_freeze.py on round30, reviewed in
   facts/block_rescan_freeze.md), with the block a parameter instead of 983000-985999. round30_shared_note (a nearby
   "Round 30"), round30_build_guard (any guard-script line on a round30 ref) and its hand list hold only for the block
   they were read for;
2. lines read by hand for the block (HAND below, path suffix and a substring next to the number, with a reason):
   Round 30's own held-block guards and notes for 953000-955999 (ROUND30_HELD and the Stage B schedule check, the
   handoff reservation, the campaign-log freeze and notice rows, the plan's text, shop26 Stage C's hold note), and,
   as a separate group, older notes that name the block free or unseen, which are neither a game nor a reservation.
A line-level pass then classifies every matching line, not only one context per (path, kind, value), so a foreign
reservation or a game in a file that also holds Round 30's own line still fails:
- committed text: every matching line on every local and remote-tracking ref (`git grep`, the refs scan's patterns);
- files on disk: every matching line of each scanned shared note and guard script, and of any file whose hit took a
  class that judges text (Linux read here, the Mac over ssh); a file that cannot be read fails.
Anything unexplained (a game on a deal in the block, another round's reservation, a line no rule names) goes into the
report's `unexplained` and the verdict is FAIL; round30_schedule.block_check_failures stays the gate.

Lines that name the block after this code was reviewed (a new campaign-log row, a handoff update) go in a hand file
(`--hand`, a JSON with `"block": "<lo>-<hi>"` and rows of class, path, substring and reason, each read by hand); the
report lists them with their source. Unreadable scan files count as resolved only through a resolution file for this block (`--resolved`, a JSON with
`"block": "<lo>-<hi>"` and round30_block_check's `resolved` map). facts/block_check_resolved.json resolves two Mac gzips
for 98[345]xxx only and is accepted for 983000-985999 alone.

    python scripts/round30_block_rescan.py --lo 953000 --hi 955999 --linux linux.json --mac mac.json \
        [--resolved facts/block_check_resolved_953000_955999.json] [--hand facts/block_hand_953000_955999.json] \
        --out notes/decisions/rust_port/round30/facts/block_check_953000_955999.json

Writes OUT (round30_block_check.py's report, plus `extra_classes`, `hand_list`, `line_pass` and `resolved_file`) and
OUT with the suffix .out. Refuses to write Track D's facts/block_check.{json,out}. Reads only, everywhere else.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import round30_block_check as bc  # noqa: E402
import round30_block_scan as bs  # noqa: E402

FACTS = ROOT / "notes" / "decisions" / "rust_port" / "round30" / "facts"
TRACKD_REPORT = FACTS / "block_check.json"
FIRST_BLOCK = (983000, 985999)
FIRST_RESOLVED = FACTS / "block_check_resolved.json"
TRACKD_SCAN_DIR = "/home/lostcase/.t3/worktrees/balatro_rl/round30-trackD/jobs/round30_trackD/block_scan/"
RESCAN_JOBS = re.compile(r"/jobs/round30_rescan[^/]*/")
SHARED_NOTES = ("notes/decisions/handoff.md", "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
                "site/lab_notebook.html", "notes/decisions/rust_port/shop26/stageC_prereg.md")
GUARD_SCRIPTS = ("scripts/rust_scripted_shop.py", "scripts/rust_shop_panel.py", "scripts/boss_list.py")

# ---- named classes, carried from round30/block_rescan_freeze.py (block-independent unless `first` says otherwise) ----
# (name, why, predicate, first): first=True holds only for 983000-985999, the block its windows were read for.
CARRIED = [
    ("trackD_scan_output", "Track D's own block-scan outputs (linux.json, mac.json, probe_*.json, check.log) in the "
     "round30-trackD worktree's ignored jobs folder: they quote every hit Track D found, so they repeat old hits",
     lambda h: h["path"].startswith(TRACKD_SCAN_DIR), False),
    ("rescan_own_output", "a Round 30 rescan's own raw scan outputs (linux.json, mac.json, times.json, file lists) in "
     "an ignored jobs/round30_rescan*/ folder", lambda h: RESCAN_JOBS.search(h["path"]) is not None, False),
    ("round30_plan", "the frozen Round 30 DC plan (round30_plan.md v4), which reserves 983000-985999 and holds "
     "953000-955999 for Round 30's Stage B; Track D's R30 pattern misses it because it sits outside round30/",
     lambda h: h["path"].endswith("notes/decisions/rust_port/round30_plan.md"), False),
    ("round30_shared_note", "a line in a shared note (handoff, campaign log, lab notebook, shop26 Stage C draft) that "
     "names Round 30 itself as the block's holder or user (read for 983000-985999 only)",
     lambda h: h["path"].endswith(SHARED_NOTES) and re.search(r"Round 30|round30|R30", h["context"]) is not None, True),
    ("round30_build_guard", "the Round 30 build's code reservation (plan section 10): ROUND30_RESERVED, the Stage B "
     "schedule check and boss_list.py's pinned no-play boss list path, held only by Round 30 branches (read for "
     "983000-985999 only: it passes any line of those files on a round30 ref)",
     lambda h: h["host"] == "git" and h["path"] in GUARD_SCRIPTS and bool(h.get("refs")) and
     all("round30" in r for r in h["refs"]), True),
]

# ---- lines read by hand: block -> [(class, path suffix, substring next to the number, why)] ----
# A substring must sit inside every scanner window of each number it covers (80 characters before, 60 after, in one
# line for committed text and across lines on disk), so it names the line itself, not a neighbour.
HAND: dict[tuple[int, int], list[tuple[str, str, str, str]]] = {
    FIRST_BLOCK: [
        ("hand_listed", "notes/decisions/handoff.md", "Candidate block **983000-985999** unplayed and unreserved",
         "Track D's PASS, in the handoff's 'Round 30 (DC) Stage F DONE' section (08:05 SGT)"),
        ("hand_listed", "notes/decisions/handoff.md", "Stage B on offered deals of 983000-985999",
         "the frozen DC plan's Stage B, in the handoff's current 'Round 30 (DC) plan FROZEN' section"),
        ("hand_listed", "notes/decisions/handoff.md", "**Freeze-time rescan** of 983000-985999",
         "next step 1 of the current Round 30 section: this rescan"),
        ("hand_listed", "site/lab_notebook.html", "printed the Ante 1 voucher of deal 983000",
         "entry 69 (round30-dc-facts) disclosure: Track D's prototype read one F1 list cell early (trackD_log.tsv row 2)"),
        ("hand_listed", "site/lab_notebook.html", "unplayed candidate deals 983000&ndash;985999",
         "entry 69 (round30-dc-facts), Track D F1 summary: the voucher list of the unplayed block"),
    ],
    (953000, 955999): [
        ("round30_held_guard", "scripts/rust_scripted_shop.py", "953000-955999 is held: every arm refused",
         "the build's guard comment: every arm refused on the held block unless route B's admission carries the "
         "amendment's hash"),
        ("round30_held_guard", "scripts/rust_scripted_shop.py", "ROUND30_HELD = (953000, 955999)",
         "the build's held-block constant (plan section 10, A1)"),
        ("round30_held_guard", "scripts/rust_scripted_shop.py", "a held deal (953000-955999) comes with the amendment",
         "check_round30_deal's docstring: a held deal needs the amendment's hash"),
        ("round30_held_guard", "scripts/rust_scripted_shop.py", "or the held 953000-955999, only inside the verified",
         "check_round30_deal's docstring: the held range only inside the verified admission"),
        ("round30_held_guard", "scripts/rust_shop_panel.py", 'b not in ("983000", "953000")',
         "the Stage B schedule parser: a chunk's block is 983000 or 953000"),
        ("round30_held_guard", "scripts/rust_shop_panel.py", "in block 983000|953000 on mac|linux",
         "the Stage B schedule parser's refusal message"),
        ("round30_held_note", "notes/decisions/handoff.md", "**953000-955999 held",
         "the handoff's deal reservation: held for Round 30's second block, used only under 7.6 (ii)"),
        ("round30_held_note", "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
         "held: 953000-955999 (second block, rejects all",
         "the campaign log's Round 30 freeze row (2026-11-23T00:56:09Z)"),
        ("round30_held_note", "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
         "23 Nov): 953000-955999 (Round 30 second Stage B block)",
         "the campaign log's shop26 Stage C row recording Round 30's deal notice (2026-11-23T00:46:14Z)"),
        ("round30_held_note", "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
         "nothing on 983000-985999 or 953000-955999",
         "the campaign log's Round 30 build delegation row (2026-11-23T00:58:13Z): the build plays neither block"),
        ("round30_held_note", "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
         "(ii) second block 953000-955999 named, checked by dated",
         "the campaign log's Round 30 DC plan council r1 row (2026-11-23T00:32:15Z): the plan names the second block"),
        ("round30_held_note", "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
         "(953000-955999 held from the freeze, shop26 to be told)",
         "the campaign log's Round 30 DC plan council r2 row (2026-11-23T00:43:06Z): v3's should-fix items"),
        ("round30_held_note", "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
         "refs scan of 953000-955999 over all refs (116 hits",
         "the campaign log's Round 30 council r3 row (2026-11-23T00:56:09Z): the thread's pre-freeze refs scan"),
        ("round30_held_note", "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
         "constant overlaps 983000-985999 or 953000-955999.",
         "the same council r3 row: no other round's *_RESERVED constant overlaps either Round 30 block"),
        ("round30_held_note", "notes/decisions/rust_port/shop26/stageC_prereg.md",
         "953000-955999 (second block, only if",
         "shop26 Stage C's hold note: Round 30 (DC) holds the second block, so Stage C avoids it"),
        ("round30_held_note", "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
         "Deal holds unchanged (983000-985999, 953000-955999, 988006)",
         "the campaign log's shop26 Stage C row recording Round 30's A1 native/ correction (2026-11-23T01:27:45Z)"),
        ("round30_held_note", "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
         "the documented Track D command for 953000-955999 classifies",
         "the campaign log's Round 30 code review r3 row (2026-11-23T06:12:52Z): this defect's own description"),
        # older notes that name the block free or unseen, and one guard test: neither a game nor a reservation
        ("older_free_note", "notes/decisions/handoff.md",
         "951800-951999, 952450-959999, 961250-961999 (except as above)",
         "the shop22 close-out handoff (18 Nov): 'Unseen otherwise:' deal list"),
        ("older_free_note", "notes/decisions/handoff.md",
         "951800-951999, 952450-959999, 961000-969999, 971000-974999, 976030+",
         "the shop21 close-out handoff (17 Nov): 'Unseen:' deal list"),
        ("older_free_note", "notes/decisions/handoff.md",
         "951000-959999, 961000-969999, 971000-974999, 976000+.",
         "the shop19 close-out handoff (16 Nov): 'Unseen:' deal list"),
        ("older_free_note", "notes/decisions/rust_port/round28/facts/data_facts.md",
         "| 953000-959999 | unseen (mentioned only as",
         "Round 28 data facts, deal-block table: unseen"),
        ("older_free_note", "notes/decisions/rust_port/round28/facts/data_facts.out", "953000-953999: 953000, 953999",
         "Round 28 data facts readout: block numbers seen in text per 1000-block (the unseen range's endpoints)"),
        ("older_free_note", "notes/decisions/rust_port/round29/facts/data_facts.md",
         "| **953000-959999** | **7,000** | **free**", "Round 29 data facts Q7, deal-block table: free"),
        ("older_free_note", "notes/decisions/rust_port/round29/facts/data_facts.md",
         "free blocks of 3,000 or more:** 953000-959999 and", "Round 29 data facts Q7: other free blocks"),
        ("older_free_note", "notes/decisions/rust_port/round29/facts/data_facts.out", "951000-959999(1)",
         "Round 29 data facts readout Q7a: ranges named in handoff.md, with counts"),
        ("older_free_note", "notes/decisions/rust_port/round29/facts/data_facts.out", "951800-959999(1)",
         "Round 29 data facts readout Q7a: ranges named in handoff.md, with counts"),
        ("older_free_note", "notes/decisions/rust_port/round29/facts/data_facts.out", "952450-959999(2)",
         "Round 29 data facts readout Q7a: ranges named in handoff.md, with counts"),
        ("older_free_note", "notes/decisions/rust_port/round29/facts/data_facts.out",
         "953000-959999 (7000 deals): numbers in text [953000, 953999",
         "Round 29 data facts readout Q7d: numbers in text inside a candidate free block"),
        ("older_free_note", "notes/decisions/rust_port/round29/facts/data_facts.out",
         "round28/facts/data_facts.out: ['953999', '956000'", "Round 29 data facts readout Q7d: where those numbers sit"),
        ("older_free_note", "notes/decisions/rust_port/round29/facts/data_facts.py",
         "(977000, 979999), (953000, 959999), (980000, 986999)", "Round 29 data facts script: candidate free blocks"),
        ("older_free_note", "notes/decisions/rust_port/shop26/facts/facts.md",
         "951800-951999, 952450-959999, 961250-961999, 962000-962999 (reserved by",
         "shop26 facts F6e: 'Unseen' deal blocks"),
        ("older_free_note", "notes/decisions/rust_port/shop26/stageC/facts/process_facts.md",
         "(for any further need): 944000-949999, 951800-951999, 953000-959999",
         "shop26 Stage C process facts: 'Unseen and unguarded' blocks"),
        ("older_guard_test", "tests/test_shop21.py", "for deal in (933149, 933300, 951999, 953000, 796020):",
         "shop21's production-guard test: check_shop21_deal accepts 953000, outside shop21's blocks; a check, no game"),
    ],
}


def hand_file(lo: int, hi: int, path: str | None) -> list[tuple[str, str, str, str]]:
    """Lines read by hand after this code was reviewed (`--hand`): a JSON with `"block": "<lo>-<hi>"` and `rows`, each
    {class, path, substring, why}, in one of the hand classes this block already uses; else refused."""
    if path is None:
        return []
    doc = json.loads(Path(path).read_text())
    if doc.get("block") != f"{lo}-{hi}":
        raise SystemExit(f"{path}: not a hand file for {lo}-{hi} (needs \"block\": \"{lo}-{hi}\")")
    known = {c for c, _, _, _ in HAND.get((lo, hi), [])}
    rows = []
    for r in doc.get("rows") or []:
        if r.get("class") not in known or len(r.get("substring") or "") < 20 or not r.get("path") or not r.get("why"):
            raise SystemExit(f"{path}: row {r} needs a class in {sorted(known)}, a path, a reason and a substring of "
                             f"at least 20 characters")
        rows.append((r["class"], r["path"], r["substring"], r["why"]))
    return rows


def classes(lo: int, hi: int, added=()) -> list[tuple[str, str, object]]:
    """Track D's CLASSES, then the carried classes that hold for this block, then this block's hand list (with the
    rows of a --hand file)."""
    extra = [(n, w, f) for n, w, f, first in CARRIED if not first or (lo, hi) == FIRST_BLOCK]
    hand = HAND.get((lo, hi), []) + list(added)
    for name in dict.fromkeys(c for c, _, _, _ in hand):
        rows = [(p, s) for c, p, s, _ in hand if c == name]
        extra.append((name, f"a line read by hand and listed in HAND for {lo}-{hi} with its reason",
                      lambda h, rows=rows: any(h["path"].endswith(p) and s in h["context"] for p, s in rows)))
    return bc.CLASSES + extra


# disk files that get the line-level pass: a hit in a class that judges a line by its text, or any hit in a shared
# note or a guard script (Round 30's own references sit there, whichever class their first context took)
CONTENT_CLASSES = {"round30_shared_note"} | {c for rows in HAND.values() for c, _, _, _ in rows}
LINE_PASS_FILES = SHARED_NOTES + GUARD_SCRIPTS


def classify(h: dict, cls: list) -> str:
    for name, _why, f in cls:
        if f(h):
            return name
    return "unexplained"


# ---- the line-level pass ----
def windows(path: str, host: str, text: bytes, lo: int, hi: int, refs=None) -> list[dict]:
    """Every scanner hit of one line or buffer, each with its own context window (round30_block_scan.scan_buf)."""
    out: list[dict] = []
    bs.scan_buf(text, lo, hi, lambda _p, kind, value, ctx: out.append(
        {"host": host, "path": path, "kind": kind, "value": value, "context": ctx(),
         **({"refs": list(refs)} if refs is not None else {})}))
    return out


def list_refs() -> list[str]:
    refs = subprocess.run(["git", "-C", str(bc.HOME), "for-each-ref", "--format=%(refname:short)", "refs/heads",
                           "refs/remotes"], capture_output=True, text=True, check=True).stdout.split()
    return [r for r in refs if not r.endswith("/HEAD") and r != "origin"]


def grep_ref(ref: str, lo: int, hi: int) -> list[tuple[str, bytes]]:
    """(path, line) of every line on `ref` that the refs scan's patterns match, in its two `git grep` calls
    (round30_block_check.refs_scan; one call with all three patterns runs about 100 times slower)."""
    prefixes = sorted({str(x)[:3] for x in range(lo, hi + 1)})
    out = set()
    for pats in ([rf"({'|'.join(prefixes)})[0-9]{{3}}"],
                 [r"9[0-9]{5}[[:space:]]*(-|–|to|,|\.\.)[[:space:]]*9[0-9]{5}", r"seed[_-]offset"]):
        res = subprocess.run(["git", "-C", str(bc.HOME), "grep", "-I", "-E", *[x for q in pats for x in ("-e", q)],
                              ref, "--", "."], capture_output=True)
        if res.returncode not in (0, 1):
            raise SystemExit(f"git grep {ref} failed: {res.stderr[:200]!r}")
        for line in res.stdout.split(b"\n"):
            if line:
                _, path, text = line.split(b":", 2)
                out.add((path.decode("utf-8", "replace"), text))
    return sorted(out)


def committed_lines(lo: int, hi: int, cls: list) -> tuple[list[dict], int, int]:
    """Every matching committed line on every ref, classified window by window; returns (unexplained, lines, refs)."""
    agg: dict[tuple[str, bytes], set] = collections.defaultdict(set)
    refs = list_refs()
    for ref in refs:
        for path, text in grep_ref(ref, lo, hi):
            agg[(path, text)].add(ref)
    bad = []
    for (path, text), rs in agg.items():
        for w in windows(path, "git", text, lo, hi, sorted(rs)):
            if classify(w, cls) == "unexplained":
                bad.append({**w, "source": "line pass, committed"})
    return bad, len(agg), len(refs)


READER = r'''
import gzip, json, re, sys
PAT = re.compile(PATTERN)
res = {}
for p in json.loads(sys.stdin.readline()):
    try:
        op = gzip.open if p.endswith(".gz") else open
        with op(p, "rb") as f:
            res[p] = {"lines": [l.decode("utf-8", "replace") for l in f if PAT.search(l)]}
    except Exception as e:
        res[p] = {"error": repr(e)[:200]}
print(json.dumps(res))
'''


def reader_code(lo: int, hi: int) -> str:
    prefixes = sorted({str(x)[:3] for x in range(lo, hi + 1)})
    pat = rf"({'|'.join(prefixes)})[0-9]{{3}}|9[0-9]{{5}}\s*(?:-|\xe2\x80\x93|to|,|\.\.)\s*9[0-9]{{5}}|seed[_-]offset"
    return READER.replace("PATTERN", repr(pat.encode()))


def read_lines(host: str, paths: list[str], lo: int, hi: int) -> dict:
    """{path: {"lines": [...]} or {"error": ...}}: every line of each file that the scanner's patterns may match, read on
    Linux here and on the Mac over one ssh stdin (the program, then the path list)."""
    if not paths:
        return {}
    code = reader_code(lo, hi)
    if host == "linux":
        r = subprocess.run([sys.executable, "-I", "-c", code], input=json.dumps(paths) + "\n", capture_output=True,
                           text=True, check=True)
    else:
        wrapper = "import sys\nsrc = sys.stdin.readline()\nexec(compile(__import__('json').loads(src), 'reader', 'exec'))\n"
        r = subprocess.run(["ssh", "mac", "cd /tmp && python3 -I -c " + "'" + wrapper.replace("'", "'\"'\"'") + "'"],
                           input=json.dumps(code) + "\n" + json.dumps(paths) + "\n", capture_output=True, text=True,
                           check=True)
    return json.loads(r.stdout)


def disk_lines(hits: list[dict], lo: int, hi: int, cls: list) -> tuple[list[dict], list[dict], dict]:
    """Every matching line of each disk file LINE_PASS_FILES or CONTENT_CLASSES name; returns (unexplained, unreadable,
    stats)."""
    bad, unread, stats = [], [], {}
    for host in ("linux", "mac"):
        paths = sorted({h["path"] for h in hits if h["host"] == host and h["kind"] != "path" and
                        (h["class"] in CONTENT_CLASSES or h["path"].endswith(LINE_PASS_FILES))})
        got = read_lines(host, paths, lo, hi)
        stats[host] = {"files": len(paths), "lines": 0}
        for p in paths:
            v = got.get(p) or {"error": "not read"}
            if "error" in v:
                unread.append({"path": p, "error": f"line pass ({host}): {v['error']}"})
                continue
            for ln in v["lines"]:
                stats[host]["lines"] += 1
                for w in windows(p, host, ln.encode(), lo, hi):
                    if classify(w, cls) == "unexplained":
                        bad.append({**w, "source": f"line pass, {host} disk"})
    return bad, unread, stats


# ---- the report ----
def resolved_doc(lo: int, hi: int, path: str | None) -> dict:
    if path is None:
        return {"note": f"no resolution file given for {lo}-{hi}", "resolved": {}}
    p = Path(path)
    doc = json.loads(p.read_text())
    if doc.get("block") != f"{lo}-{hi}" and not ((lo, hi) == FIRST_BLOCK and p.resolve() == FIRST_RESOLVED.resolve()):
        raise SystemExit(f"{path}: not a resolution file for {lo}-{hi} (needs \"block\": \"{lo}-{hi}\")")
    return doc


def run_check(lo: int, hi: int, linux: str, mac: str, resolved: dict, cls: list) -> tuple[dict, str]:
    """round30_block_check.main, unchanged, with this block's classes and resolution file and its output in a scratch
    folder; the module's CLASSES and OUT are restored afterwards."""
    saved_classes, saved_out, argv = bc.CLASSES[:], bc.OUT, sys.argv
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "block_check_resolved.json").write_text(json.dumps(resolved))
        try:
            bc.CLASSES[:] = cls
            bc.OUT = Path(tmp)
            sys.argv = ["round30_block_check.py", "--lo", str(lo), "--hi", str(hi), "--linux", linux, "--mac", mac]
            bc.main()
        finally:
            bc.CLASSES[:] = saved_classes
            bc.OUT = saved_out
            sys.argv = argv
        return json.loads(Path(tmp, "block_check.json").read_text()), Path(tmp, "block_check.out").read_text()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lo", type=int, required=True)
    ap.add_argument("--hi", type=int, required=True)
    ap.add_argument("--linux", required=True)
    ap.add_argument("--mac", required=True)
    ap.add_argument("--resolved", default=None, help="a resolution file for this block (see the docstring)")
    ap.add_argument("--hand", default=None, help="lines read by hand after review, for this block (see hand_file)")
    ap.add_argument("--out", default=None, help="report path (default facts/block_check_<lo>_<hi>.json)")
    a = ap.parse_args(argv)
    out = Path(a.out) if a.out else FACTS / f"block_check_{a.lo}_{a.hi}.json"
    if out.resolve() in (TRACKD_REPORT.resolve(), TRACKD_REPORT.with_suffix(".out").resolve()) or \
            out.name in ("block_check.json", "block_check.out"):
        raise SystemExit(f"{out}: Track D's 983000-985999 report path; write this block's report elsewhere")
    added = hand_file(a.lo, a.hi, a.hand)
    cls = classes(a.lo, a.hi, added)
    doc, check_out = run_check(a.lo, a.hi, a.linux, a.mac, resolved_doc(a.lo, a.hi, a.resolved), cls)
    git_bad, n_lines, n_refs = committed_lines(a.lo, a.hi, cls)
    disk_bad, unread, disk_stats = disk_lines(doc["hits"], a.lo, a.hi, cls)
    doc["unexplained"] += git_bad + disk_bad
    doc["unreadable"] += unread
    if doc["unexplained"] or doc["unreadable"]:
        doc["verdict"] = "FAIL"
    n_extra = len(cls) - len(bc.CLASSES)
    doc["extra_classes"] = [n for n, _, _ in cls[len(cls) - n_extra:]]
    doc["hand_list"] = [{"class": c, "path": p, "substring": s, "why": w, "source": src}
                        for rows, src in ((HAND.get((a.lo, a.hi), []), "code"), (added, a.hand)) for c, p, s, w in rows]
    doc["resolved_file"] = a.resolved
    doc["line_pass"] = {"committed_lines": n_lines, "refs": n_refs, "disk": disk_stats,
                        "unexplained": len(git_bad) + len(disk_bad), "unreadable": len(unread)}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1) + "\n")
    L = [f"Round 30 block rescan, block {a.lo}-{a.hi}: {doc['verdict']} (report {out})",
         f"line pass: {n_lines} committed lines on {n_refs} refs, disk {disk_stats}; "
         f"{len(git_bad) + len(disk_bad)} unexplained, {len(unread)} unreadable",
         "extra classes: " + ", ".join(doc["extra_classes"])]
    for h in git_bad + disk_bad:
        L.append(f"  UNEXPLAINED ({h['source']}) {h['path']} {h['kind']} {h['value']}: {h['context'][:200]!r}")
    for e in unread:
        L.append(f"  UNREADABLE {e['path']}: {e['error']}")
    out.with_suffix(".out").write_text("\n".join(L) + "\n\n--- round30_block_check output ---\n" + check_out)
    print("\n".join(L[:40]))
    return 0 if doc["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
