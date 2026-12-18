"""Per-test comparison: before the cut (50f606de), the branch now, and the rehearsal with the deletion.
Usage: compare2.py SCRATCH WORKTREE"""
import html
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

S, WT = Path(sys.argv[1]), Path(sys.argv[2])
dele = {l.strip() for l in (S / "del/all.txt").read_text().splitlines() if l.strip()}


def load(p):
    out = {}
    for tc in ET.parse(p).iter("testcase"):
        cls, name = tc.get("classname") or "", tc.get("name")
        if not cls:                                  # a module-level skip or collection entry
            continue
        st = "pass"
        for ch in tc:
            st = {"failure": "fail", "error": "fail", "skipped": "skip"}.get(ch.tag, st)
        out[(cls, name)] = st
    return out


def file_of(cls):
    parts = cls.split(".")
    return "/".join(parts[:2]) + ".py" if parts[0] == "tests" else cls


def last(log):
    return (S / log).read_text().strip().splitlines()[-1]


base, head, sim = load(S / "junit_base50.xml"), load(S / "junit_head.xml"), load(S / "junit_sim3.xml")


def diff(a, b, keep):
    common = [k for k in set(a) & set(b) if keep(k)]
    ch = sorted((k, a[k], b[k]) for k in common if a[k] != b[k])
    return len(common), ch


kept = lambda k: file_of(k[0]) not in dele
n1, ch1 = diff(base, head, kept)          # the committed cut (training, eval path, tests moved)
n2, ch2 = diff(head, sim, kept)           # the deletion
retired = sorted({(file_of(k[0]), k[1].split("[")[0]) for k in set(head) - set(sim) if kept(k)})
added = sorted({(file_of(k[0]), k[1].split("[")[0]) for k in set(sim) - set(head)})
moved1 = sorted({(file_of(k[0]), k[1].split("[")[0]) for k in set(base) - set(head) if kept(k)})
fmt = lambda ch: "; ".join(f"{k[0].split('.')[-1]}::{k[1]} {a} to {b}" for k, a, b in ch)
res = {
    "base_line": last("base50_full.log"), "head_line": last("head_full.log"), "sim_line": last("sim_full3.log"),
    "common": n2, "kept_same": n2 - len(ch2), "changed": len(ch2), "changed_list": fmt(ch2),
    "new_fail": sum(b == "fail" for _, a, b in ch2), "new_skip": sum(b == "skip" and a != "skip" for _, a, b in ch2),
    "cut_common": n1, "cut_changed": len(ch1), "cut_changed_list": fmt(ch1),
    "cut_gone_from_kept_files": [f"{f}::{n}" for f, n in moved1],
    "retired_tests": len(retired), "retired_files": len({f for f, _ in retired}),
    "retired_html": "".join(f"<li><code>{html.escape(Path(f).name)}</code> {html.escape(n)}</li>" for f, n in retired),
    "added": [f"{f}::{n}" for f, n in added],
}
mods = "|".join(Path(p).stem for p in dele if p.endswith(".py"))
out = subprocess.run(f"git ls-files notes | xargs grep -l -E '^(import|from) ({mods})\\b'", shell=True, cwd=WT,
                     capture_output=True, text=True).stdout
res["note_scripts"] = len(out.split())
res["changed_note"] = "" if not ch2 else f" ({fmt(ch2)})"
(S / "del/compare.json").write_text(json.dumps(res, indent=1))
print(json.dumps({k: v for k, v in res.items() if k != "retired_html"}, indent=1))
