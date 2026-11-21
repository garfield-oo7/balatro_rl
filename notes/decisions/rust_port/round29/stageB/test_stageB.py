"""Stub test of the Round 29 Stage B operator scripts (stageB_mac.sh, stageB_linux.sh). Plays nothing.

Both scripts run for real under bash with fakes on PATH: the Python interpreter (it logs every call and imitates
rust_shop_panel.py, finalize_panel.py, machine.py and round29_check.py lists-b / chunk on the file level), ssh, scp
and rsync (the Mac is a second fake home on this machine), pmset, pgrep, and git for the job copies (HEAD = the build
head). The notes checkout uses real git against a local bare origin, so commits, pushes and the token-after-push rule
run for real. The recorded flags are then replayed through the real parsers: rust_shop_panel.main runs its whole
Round 29 precheck on the real sizing record, chunks.tsv and control lists (stopped at the manifest, before any worker),
and round29_check.main runs lists-b, chunk and stage-b up to reading an (empty) control folder.

    ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q notes/decisions/rust_port/round29/stageB/test_stageB.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
H = "e1bb69cf9237f18d5076ab19dff3e8fbb542cb70"
SIZING = ROOT / "notes/decisions/rust_port/round29/stageA/sizing.json"
SD = "notes/decisions/rust_port/round29/stageB"
MOVED_START, EMPTY_START = 980250, 980050          # B05 moved to Linux, B01 an empty list

FAKE_PY = r'''#!{real}
import gzip, hashlib, json, os, pathlib, sys
exe = os.path.abspath(sys.argv[0])
machine = "mac" if "/.venvs/" in exe else "linux"
script = os.path.basename(sys.argv[1]) if len(sys.argv) > 1 else ""
args = sys.argv[2:]
state = pathlib.Path(os.environ["FAKE_STATE"])
with open(state / "calls.jsonl", "a") as f:
    f.write(json.dumps({"machine": machine, "script": script, "argv": args, "cwd": os.getcwd()}) + "\n")
def opt(name):
    return args[args.index(name) + 1] if name in args else None
def once(kind, name):
    if name in os.environ.get(kind, "").split(","):
        m = state / f"{kind}_{name}"
        if not m.exists():
            m.write_text("x")
            return True
    return False
def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
if script == "machine.py":
    print("fake machine.py"); sys.exit(0)
if script == "rust_shop_panel.py":
    out = pathlib.Path(opt("--out")); arm = opt("--arms")
    pairs = [l.split() for l in open(opt("--lh-deal-list")).read().splitlines() if l.strip()]
    man = json.dumps({"argv": args}, sort_keys=True)
    if (out / "manifest.json").exists() and (out / "manifest.json").read_text() != man:
        print("this start differs from the pinned manifest"); sys.exit(5)
    (out / "ckpt").mkdir(parents=True, exist_ok=True)
    (out / "manifest.json").write_text(man)
    rows = {}
    for a, d in pairs:
        rows.setdefault(a, []).append({"row": {"seed": int(d)}})
    if once("FAKE_FAIL", out.name):              # a crash with a partial checkpoint
        a, v = next(iter(rows.items()))
        (out / "ckpt" / f"{a}_{arm}.jsonl").write_text(json.dumps(v[0]) + "\n"); sys.exit(3)
    for a, v in rows.items():
        (out / "ckpt" / f"{a}_{arm}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in v))
    (out / "results.json").write_text(json.dumps({"seed_offset": None, "results": [{"agent": a, "arm": arm,
                                                  "rows": [x["row"] for x in v]} for a, v in rows.items()]}))
    print(json.dumps({"games": len(pairs)})); sys.exit(0)
if script == "finalize_panel.py":
    out = pathlib.Path(args[0]); assert pathlib.Path(opt("--list")).exists()
    if once("FAKE_FINFAIL", out.name):
        sys.exit(4)
    for f in [out / "results.json", *sorted((out / "ckpt").glob("*.jsonl"))]:
        if f.exists():
            f.with_name(f.name + ".gz").write_bytes(gzip.compress(f.read_bytes(), mtime=0)); f.unlink()
    assert (out / "results.json.gz").exists()
    (out / "finalized.json").write_text(json.dumps({"list_file": sha(opt("--list"))}))
    sys.exit(0)
if script == "round29_check.py" and args[0] == "lists-b":
    out = pathlib.Path(opt("--out")); rc = out.with_name(out.stem + ".receipt.json")
    ctl = pathlib.Path(opt("--control")); start = int(args[args.index("--deals") + 1])
    if not ((ctl / "results.json.gz").exists() and (ctl / "manifest.json").exists()) or (ctl / "results.json").exists():
        print("REFUSED: control not finalized"); sys.exit(2)
    if rc.exists():
        print("REFUSED: receipt exists"); sys.exit(2)
    empty = str(start) in os.environ.get("FAKE_EMPTY", "").split(",")
    out.write_text("" if empty else "".join(f"shop13c_s{k}+ov2 {start + 4 * k - 1}\n" for k in (1, 2, 3)))
    m = opt("--machine")
    binds = {"chunk_start": start, "machine": m, "wheel_sha256": json.loads(os.environ["FAKE_WHEELS"])[m],
             "sizing_sha256": opt("--sizing-sha256"), "schedule_sha256": opt("--schedule-sha256"),
             "approval_sha256": opt("--approval-sha256") or "", "reassignment_sha256": opt("--reassignment-sha256") or "",
             "list_sha256": sha(out), "control_results_sha256": sha(ctl / "results.json.gz")}
    rc.write_text(json.dumps({"tool": "round29_check receipt", "gate": "chunk-control", "status": "PASS",
                              "build_head": opt("--build-head"), "binds": binds}, indent=1))
    print(f"lists-b {start}: PASS"); sys.exit(0)
if script == "round29_check.py" and args[0] == "chunk":
    t = opt("--treatment")
    assert t == "-" or (pathlib.Path(t) / "results.json.gz").exists(), t
    print(f"chunk {args[args.index('--deals') + 1]}: PASS"); sys.exit(0)
print("fake python: unknown call", sys.argv); sys.exit(9)
'''

FAKES = {
    "ssh": r'''#!/bin/bash
while [ $# -gt 0 ]; do case $1 in -o) shift 2;; -*) shift;; *) break;; esac; done
host=$1; shift
[ "$host" = mac ] || exit 255
cd "$FAKE_MAC_HOME" && HOME="$FAKE_MAC_HOME" bash -c "$*"
''',
    "scp": r'''#!/bin/bash
a=(); for x in "$@"; do case $x in -q) ;; mac:*) a+=("$FAKE_MAC_HOME/${x#mac:}");; *) a+=("$x");; esac; done
exec cp "${a[@]}"
''',
    "rsync": r'''#!/bin/bash
a=(); for x in "$@"; do case $x in mac:*) a+=("$FAKE_MAC_HOME/${x#mac:}");; *) a+=("$x");; esac; done
exec /usr/bin/rsync "${a[@]}"
''',
    "pmset": r'''#!/bin/bash
if [ -e "$FAKE_STATE/battery" ]; then echo "Now drawing from 'Battery Power'"; else echo "Now drawing from 'AC Power'"; fi
echo " -InternalBattery-0 (id=1)	90%; charged"
''',
    "pgrep": "#!/bin/bash\nexit 1\n",
    "git": r'''#!/bin/bash
if [ "$1" = -C ] && [ "$3" = commit ] && [ -n "${FAKE_COMMIT_FAIL:-}" ] && [[ "$5" == *"$FAKE_COMMIT_FAIL"* ]] \
    && [ ! -e "$FAKE_STATE/commit_failed" ]; then
  touch "$FAKE_STATE/commit_failed"; echo "fake commit failure" >&2; exit 1
fi
if [ "$1" != -C ] && [[ "$PWD" == */jobs/round29/run ]]; then
  case "$1" in rev-parse) echo "$FAKE_HEAD"; exit 0;; status) exit 0;; esac
fi
exec /usr/bin/git "$@"
''',
}


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def git(*a, cwd=None):
    return subprocess.run(["/usr/bin/git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout


class World:
    """Two fake homes (mac, linux), the fakes on PATH, a bare origin holding the committed stageB files."""

    def __init__(self, tmp: Path, **env):
        import shop22_check as c22
        self.tmp, self.state = tmp, tmp / "state"
        self.mac, self.linux = tmp / "mac", tmp / "linux"
        self.state.mkdir()
        bin_ = tmp / "bin"
        bin_.mkdir()
        for name, text in FAKES.items():
            (bin_ / name).write_text(text)
            (bin_ / name).chmod(0o755)
        fake_py = FAKE_PY.replace("{real}", sys.executable)
        for py in (self.mac / "personal_projects/balatro_rl/.venvs/py-rust023/bin/python",
                   self.linux / ".cache/jdvenvs/py-rust023/bin/python"):
            py.parent.mkdir(parents=True)
            py.write_text(fake_py)
            py.chmod(0o755)
        self.mjob = self.mac / "personal_projects/balatro_rl/jobs/round29"
        self.ljob = self.linux / "personal_projects/balatro_rl/jobs/round29"
        for j in (self.mjob, self.ljob):
            (j / "run").mkdir(parents=True)          # the job copy (git faked); out/ is made by the scripts
        dep = self.mjob / "stageB"                    # the Mac deployment (README step 2)
        dep.mkdir()
        for f in ("stageB_mac.sh", "chunks.tsv", "control_lists.sha256"):
            shutil.copy(HERE / f, dep / f)
        shutil.copytree(HERE / "control_lists", dep / "control_lists")
        shutil.copy(SIZING, dep / "sizing.json")
        (self.ljob / "stageB").mkdir()
        shutil.copy(HERE / "stageB_linux.sh", self.ljob / "stageB" / "stageB_linux.sh")
        seed = tmp / "seed"                           # origin: the committed notes (stageB without lists/, sizing)
        (seed / SD).mkdir(parents=True)
        for f in ("chunks.tsv", "progress.tsv", "control_lists.sha256"):
            shutil.copy(HERE / f, seed / SD / f)
        shutil.copytree(HERE / "control_lists", seed / SD / "control_lists")
        (seed / SIZING.relative_to(ROOT)).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(SIZING, seed / SIZING.relative_to(ROOT))
        self.env = {**{k: v for k, v in os.environ.items() if k not in ("LHF_H2_CHECK",)},
                    "PATH": f"{bin_}:{os.environ['PATH']}", "FAKE_STATE": str(self.state),
                    "FAKE_MAC_HOME": str(self.mac), "FAKE_HEAD": H, "STAGEB_SLEEP": "0.05",
                    "FAKE_WHEELS": json.dumps({m: e["wheel_sha256"] for m, e in c22.PLATFORM_ENGINES.items()}),
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
                    "GIT_COMMITTER_EMAIL": "t@example.invalid", **env}
        git("init", "-q", "-b", "jackdaw-rust-upgrade", cwd=seed)
        git("add", "-A", cwd=seed)
        subprocess.run(["/usr/bin/git", "commit", "-qm", "seed"], cwd=seed, check=True, env=self.env)
        self.origin = tmp / "origin.git"
        git("clone", "-q", "--bare", str(seed), str(self.origin))
        self.sched = self.linux / ".t3/worktrees/balatro_rl/round29-sched"
        self.sched.parent.mkdir(parents=True)
        git("clone", "-q", str(self.origin), str(self.sched))
        git("checkout", "-q", "--detach", "origin/jackdaw-rust-upgrade", cwd=self.sched)
        self.mo, self.lo = self.mjob / "out", self.ljob / "out"

    def mac_run(self, *a, wait=True):
        cmd = ["bash", str(self.mjob / "stageB" / "stageB_mac.sh"), *a]
        p = subprocess.Popen(cmd, env={**self.env, "HOME": str(self.mac)}, cwd=self.tmp)
        return p.wait(timeout=120) if wait else p

    def linux_start(self):
        return subprocess.Popen(["bash", str(self.ljob / "stageB" / "stageB_linux.sh")],
                                env={**self.env, "HOME": str(self.linux)}, cwd=self.tmp)

    def calls(self) -> list[dict]:
        p = self.state / "calls.jsonl"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def origin_progress(self) -> list[dict]:
        text = git("show", f"jackdaw-rust-upgrade:{SD}/progress.tsv", cwd=self.origin)
        rows = [x.split("\t") for x in text.splitlines()]
        return [dict(zip(rows[0], r)) for r in rows[1:]]

    def move(self, start: int):
        """README 'Move a chunk to Linux': the Mac marker first, then the record committed and pushed to origin."""
        k = (start - 980000) // 50
        (self.mo).mkdir(parents=True, exist_ok=True)
        (self.mo / f"B{k:02d}_MOVED").write_text("moved\n")
        op = self.tmp / "operator"
        git("clone", "-q", str(self.origin), str(op))
        rec = {"tool": "round29 reassignment", "schedule_sha256": sha(HERE / "chunks.tsv"), "build_head": H,
               "sizing_sha256": sha(SIZING), "chunk_start": start, "from": "mac", "to": "linux", "unstarted": True,
               "prior_launches": [], "logged": "2026-11-22 03:10 SGT, Mac on battery, owner silent"}
        (op / SD / "reassign").mkdir(parents=True)
        (op / SD / "reassign" / f"B{k:02d}.json").write_text(json.dumps(rec, indent=1) + "\n")
        git("add", "-A", cwd=op)
        subprocess.run(["/usr/bin/git", "commit", "-qm", f"move B{k:02d}"], cwd=op, check=True, env=self.env)
        git("push", "-q", "origin", "HEAD:jackdaw-rust-upgrade", cwd=op)


def until(cond, timeout=90, what=""):
    t0 = time.time()
    while not cond():
        if time.time() - t0 > timeout:
            raise AssertionError(f"timed out waiting for {what}")
        time.sleep(0.1)


def idx(calls, pred) -> list[int]:
    return [i for i, c in enumerate(calls) if pred(c)]


def out_of(c) -> str:
    a = c["argv"]
    return Path(a[a.index("--out") + 1]).name if "--out" in a else Path(a[0]).name


@pytest.fixture(scope="module")
def flow(tmp_path_factory):
    """First chunk only, then --all with a crash (resume), a finalize crash after results (no relaunch), an empty
    list (B01) and a chunk moved to Linux (B05), to the end on both sides."""
    w = World(tmp_path_factory.mktemp("flow"), FAKE_EMPTY=str(EMPTY_START), FAKE_FAIL="B02_treatment",
              FAKE_FINFAIL="B03_control")
    w.move(MOVED_START)
    lin = w.linux_start()
    r = {"first": w.mac_run()}
    r["first_calls"] = w.calls()
    until(lambda: w.origin_progress()[0]["status"] == "done", what="row 0 done")
    r["crash"] = w.mac_run("--all")
    r["crash_failed"] = (w.mo / "stageB_FAILED").exists()
    (w.mo / "stageB_FAILED").unlink()
    r["fin"] = w.mac_run("--all")
    (w.mo / "stageB_FAILED").unlink()
    r["last"] = w.mac_run("--all")
    r["linux"] = lin.wait(timeout=180)
    return w, r


def test_first_chunk_only_stops_after_one_chunk(flow):
    w, r = flow
    assert r["first"] == 0
    first = r["first_calls"]
    assert {out_of(c) for c in first if c["script"] == "rust_shop_panel.py"} == {"B00_control", "B00_treatment"}
    assert "FIRST_CHUNK_ONLY: stopped after B00" in (w.mo / "stageB_status.txt").read_text()


def test_order_of_steps_and_token_after_push(flow):
    w, _ = flow
    c = w.calls()
    step = lambda s, name, m: idx(c, lambda x: x["script"] == s and out_of(x) == name and x["machine"] == m)  # noqa: E731
    lb = idx(c, lambda x: x["script"] == "round29_check.py" and x["argv"][0] == "lists-b" and "980000" in x["argv"])
    ch = idx(c, lambda x: x["script"] == "round29_check.py" and x["argv"][0] == "chunk" and "980000" in x["argv"])
    seq = [step("rust_shop_panel.py", "B00_control", "mac")[0], step("finalize_panel.py", "B00_control", "mac")[0],
           lb[0], step("rust_shop_panel.py", "B00_treatment", "mac")[0],
           step("finalize_panel.py", "B00_treatment", "mac")[0], ch[0]]
    assert seq == sorted(seq), seq
    log = (w.ljob / "logs" / "stageB_linux_status.txt").read_text().splitlines()
    pushed = [i for i, x in enumerate(log) if "committed and pushed: Round 29 Stage B B00: control validated" in x]
    token = [i for i, x in enumerate(log) if "B00: token written" in x]
    assert pushed and token and pushed[0] < token[0]
    tok = (w.mo / "B00_TOKEN").read_text().split()
    assert tok == [sha(w.mo / "B00_list.txt"), sha(w.mo / "B00_list.receipt.json")]


def test_resume_after_a_crash_and_no_relaunch_of_a_finished_out(flow):
    w, r = flow
    assert r["crash"] == 1 and r["crash_failed"] and r["fin"] == 1 and r["last"] == 0
    c = w.calls()
    t2 = [x["argv"] for x in c if x["script"] == "rust_shop_panel.py" and out_of(x) == "B02_treatment"]
    assert len(t2) == 2 and t2[0] == t2[1]                      # the same start, resumed into the same out
    assert len([x for x in c if x["script"] == "rust_shop_panel.py" and out_of(x) == "B03_control"]) == 1
    assert len([x for x in c if x["script"] == "finalize_panel.py" and out_of(x) == "B03_control"]) == 2
    assert "B03_control: results present; no launch, finalize only" in (w.mo / "stageB_status.txt").read_text()
    assert not any("--fresh" in x["argv"] for x in c)


def test_empty_list_token_path(flow):
    w, _ = flow
    c = w.calls()
    assert (w.mo / "B01_TOKEN").read_text().split()[0] == "EMPTY"
    assert not [x for x in c if x["script"] == "rust_shop_panel.py" and out_of(x) == "B01_treatment"]
    chk = [x["argv"] for x in c if x["script"] == "round29_check.py" and x["argv"][0] == "chunk" and
           str(EMPTY_START) in x["argv"]]
    assert chk and chk[0][chk[0].index("--treatment") + 1] == "-"
    row = w.origin_progress()[1]
    assert row["treatment_out"] == "-" and row["list_sha256"] == hashlib.sha256(b"").hexdigest()
    assert row["status"] == "done" and row["receipt_sha256"]


def test_moved_chunk_runs_on_linux_and_the_mac_skips_it(flow):
    w, _ = flow
    c = w.calls()
    b05 = [x for x in c if "B05" in json.dumps(x["argv"]) or str(MOVED_START) in x["argv"]]
    assert b05 and all(x["machine"] == "linux" for x in b05)
    panels = [x["argv"] for x in b05 if x["script"] == "rust_shop_panel.py"]
    assert len(panels) == 2 and all("--round29-reassignment" in a and a[a.index("--workers") + 1] == "6" for a in panels)
    for x in b05:
        if x["script"] == "round29_check.py":
            assert x["argv"][x["argv"].index("--machine") + 1] == "linux" and "--reassignment" in x["argv"]
    row = w.origin_progress()[5]
    assert row["machine"] == "linux" and row["reassignment"].endswith("reassign/B05.json") and row["status"] == "done"
    assert "B05: moved (B05_MOVED), skipped on the Mac" in (w.mo / "stageB_status.txt").read_text()


def test_both_sides_finish_with_fixed_flags_and_no_outcome_words(flow):
    w, r = flow
    assert r["linux"] == 0 and (w.lo / "STAGEB_ALL_DONE").exists() and (w.mo / "stageB_games_DONE").exists()
    assert all(x["status"] == "done" for x in w.origin_progress())
    for x in w.calls():
        if x["script"] == "rust_shop_panel.py":
            a = x["argv"]
            assert a[a.index("--chunks") + 1] == "4"
            assert a[a.index("--workers") + 1] == ("12" if x["machine"] == "mac" else "6")
    for f in (w.mo / "stageB_status.txt", w.ljob / "logs" / "stageB_linux_status.txt"):
        assert not re.search(r"blind|\bwins?\b|differ|\bP\b", f.read_text(), re.I), f


def test_stop_file_and_power_gate(tmp_path):
    w = World(tmp_path)
    (w.state / "battery").write_text("x")
    p = w.mac_run("--all", wait=False)
    until(lambda: (w.mo / "stageB_WAIT_AC").exists(), what="WAIT_AC")
    assert not w.calls()                                          # nothing launched on battery
    (w.state / "battery").unlink()
    until(lambda: (w.mo / "B00_control_DONE").exists(), what="B00 control")
    (w.mo / "STOP_stageB").write_text("")
    assert p.wait(timeout=30) == 0 and (w.mo / "stageB_STOPPED").exists()
    assert "STOP_stageB while waiting for B00_TOKEN" in (w.mo / "stageB_status.txt").read_text()
    w.lo.mkdir(parents=True, exist_ok=True)
    (w.lo / "STOP_stageB_linux").write_text("")
    assert w.linux_start().wait(timeout=60) == 0                  # the committer pulls nothing past its STOP file
    assert "STOP_stageB_linux before B00" in (w.ljob / "logs" / "stageB_linux_status.txt").read_text()


def test_committer_restart_commits_a_row_left_by_a_stop(tmp_path):
    """The B00 list commit fails once (staged, not committed): the committer stops before any token, its failure
    reaches the Mac under its own name, and the restarted unit commits the pending row, pushes, writes the token and
    finishes the chunk without a second lists-b."""
    w = World(tmp_path, FAKE_COMMIT_FAIL="B00: control validated")
    lin = w.linux_start()
    mac = w.mac_run(wait=False)
    assert lin.wait(timeout=60) == 1 and (w.lo / "STAGEB_FAILED").exists()
    assert mac.wait(timeout=60) == 1 and (w.mo / "linux_committer_FAILED").exists()
    assert not (w.mo / "B00_TOKEN").exists() and not (w.mo / "stageB_FAILED").exists()
    (w.lo / "STAGEB_FAILED").unlink()
    (w.mo / "linux_committer_FAILED").unlink()
    lin = w.linux_start()
    assert w.mac_run() == 0                                       # first-chunk mode, resumed at the token
    until(lambda: w.origin_progress()[0]["status"] == "done", what="row 0 done")
    (w.lo / "STOP_stageB_linux").write_text("")
    assert lin.wait(timeout=60) == 0
    c = w.calls()
    assert len([x for x in c if x["script"] == "round29_check.py" and x["argv"][0] == "lists-b"]) == 1
    assert len([x for x in c if x["script"] == "rust_shop_panel.py" and out_of(x) == "B00_control"]) == 1
    assert "committed on restart" in git("log", "--format=%s", "jackdaw-rust-upgrade", cwd=w.origin)
    row = w.origin_progress()[0]
    assert row["list_sha256"] == sha(w.mo / "B00_list.txt") and row["receipt_sha256"] == sha(w.mo / "B00_list.receipt.json")


class Reached(Exception):
    pass


def test_flags_pass_the_real_parsers_and_prechecks(flow, monkeypatch, tmp_path, capsys):
    """Every recorded rust_shop_panel.py call passes the real argparse and the whole Round 29 precheck on the real
    sizing record, chunks.tsv and lists (stopped at the manifest, before any worker); every lists-b and chunk call
    and the README's stage-b readout pass round29_check's parser, sizing, schedule, host and chunk checks and stop
    at the empty control folder."""
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    import shop22_check as c22
    import round29_check as r29c
    w, _ = flow
    machine = {"now": "mac"}
    monkeypatch.setattr(rsp, "round28_machine", lambda: machine["now"])
    monkeypatch.setattr(rsp, "round29_engine", lambda: dict(c22.PLATFORM_ENGINES[machine["now"]]))
    monkeypatch.setattr(rsp, "round29_launch_check", lambda *a, **k: None)
    monkeypatch.setattr(rsp, "round29_manifest", lambda *a, **k: (_ for _ in ()).throw(Reached()))
    monkeypatch.setattr(rsp, "ProcessPoolExecutor", lambda *a, **k: (_ for _ in ()).throw(AssertionError("pool")))
    calls = w.calls()
    panels = [x for x in calls if x["script"] == "rust_shop_panel.py"]
    assert len(panels) >= 40
    for x in panels:
        for k in (rss.ROUND29_ADMISSION_ENV, rss.ROUND28_ADMISSION_ENV, "LHF_H2_CHECK", *rsp.SCORER_OVERRIDES):
            monkeypatch.delenv(k, raising=False)
        machine["now"] = x["machine"]
        monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", *x["argv"]])
        with pytest.raises(Reached):
            rsp.main()
        adm = json.loads(os.environ[rss.ROUND29_ADMISSION_ENV])
        assert adm["route"] == "B" and sum(len(v) for v in next(iter(adm["pairs"].values())).values()) in (3, 150)
    empty = tmp_path / "empty_control"
    empty.mkdir()
    checks = [x for x in calls if x["script"] == "round29_check.py"]
    assert {x["argv"][0] for x in checks} == {"lists-b", "chunk"} and len(checks) == 40
    for n, x in enumerate(checks):
        a = list(x["argv"])
        a[a.index("--control") + 1] = str(empty)
        if a[0] == "lists-b":
            a[a.index("--out") + 1] = str(tmp_path / f"fresh{n}" / "L.txt")
        capsys.readouterr()
        assert r29c.main(a) == 2
        assert "no results.json" in capsys.readouterr().out, a
    prog = tmp_path / "progress.tsv"                            # the README readout command on the final table
    rows = w.origin_progress()
    cols = list(rows[0])
    prog.write_text("\t".join(cols) + "\n" + "".join("\t".join(str(empty) if c == "control_out" else r[c]
                                                               for c in cols) + "\n" for r in rows))
    sched = w.sched / SD / "chunks.tsv"
    a = ["stage-b", "--chunks", str(prog), "--schedule", str(sched), "--schedule-sha256", sha(sched), "--sizing",
         str(SIZING), "--sizing-sha256", sha(SIZING), "--build-head", H, "--out", str(tmp_path / "readoutB.json")]
    capsys.readouterr()
    assert r29c.main(a) == 2 and "no results.json" in capsys.readouterr().out
