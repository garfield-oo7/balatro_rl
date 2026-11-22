"""Stub test of the Round 29 panel launcher (panel_mac.sh) and the README's Linux commands. Plays nothing.

panel_mac.sh runs for real under bash with fakes on PATH: the Mac's Python (it logs every call and imitates
rust_shop_panel.py, finalize_panel.py and machine.py at the file level), pmset, pgrep, and git for the job copy (HEAD =
the build head). The recorded launch flags are then replayed through the real parser and the whole Round 29 precheck,
on the real committed Stage B readout and HELPS receipt, stopped at the manifest before any worker. The README's
`round29_check.py panel` command runs through round29_check.main up to an empty panel folder. The README's export runs
through the real record precheck on a synthetic finalized output and receipt, stopped before anything is recorded.

    ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q notes/decisions/rust_port/round29/panel/test_panel.py
"""
from __future__ import annotations

import gzip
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
SB = ROOT / "notes/decisions/rust_port/round29/stageB"
V_SHA = "d99bef1c4e95df8baaf93343b2233f1ddc2964935b025fd83351fcff89ba7e8f"
RC_SHA = "d6ac05f9af802ea1a902eb166829d075055fbaf7d8abdd16f4f35759a063808f"
TREAT = "LHF2RR78AOa4"
AGENTS = ("shop13c_s1+ov2", "shop13c_s2+ov2", "shop13c_s3+ov2")
PANEL = range(100000, 100300)

FAKE_PY = r'''#!{real}
import gzip, json, os, pathlib, sys, time
args = sys.argv[2:]
script = os.path.basename(sys.argv[1]) if len(sys.argv) > 1 else ""
state = pathlib.Path(os.environ["FAKE_STATE"])
with open(state / "calls.jsonl", "a") as f:
    f.write(json.dumps({"script": script, "argv": args, "pid": os.getpid(),
                        "h2": os.environ.get("LHF_H2_CHECK")}) + "\n")
def opt(name):
    return args[args.index(name) + 1] if name in args else None
def once(kind):
    if os.environ.get(kind) and not (state / kind).exists():
        (state / kind).write_text("x")
        return True
    return False
if script == "machine.py":
    print("fake machine.py"); sys.exit(0)
if script == "rust_shop_panel.py":
    out = pathlib.Path(opt("--out")); arm = opt("--arms")
    agents = args[args.index("--agents") + 1:args.index("--seeds")]
    lo, n = int(opt("--seed-offset")), int(opt("--seeds"))
    man = json.dumps({"argv": args}, sort_keys=True)
    if (out / "manifest.json").exists() and (out / "manifest.json").read_text() != man:
        print("this start differs from the pinned manifest"); sys.exit(5)
    (out / "ckpt").mkdir(parents=True, exist_ok=True)
    (out / "manifest.json").write_text(man)
    if once("FAKE_FAIL"):                          # a crash with a partial checkpoint
        (out / "ckpt" / f"{agents[0]}_{arm}_part0of12.jsonl").write_text(json.dumps({"row": {"seed": lo}}) + "\n")
        sys.exit(3)
    while os.environ.get("FAKE_HOLD") and not (state / "release").exists():
        time.sleep(0.05)
    for a in agents:
        (out / "ckpt" / f"{a}_{arm}_part0of12.jsonl").write_text(
            "".join(json.dumps({"row": {"seed": s}}) + "\n" for s in range(lo, lo + n)))
    (out / "results.json").write_text(json.dumps({"seed_offset": lo, "n": n, "results": [
        {"agent": a, "arm": arm, "rows": [{"seed": s} for s in range(lo, lo + n)]} for a in agents]}))
    print(json.dumps({"games": n * len(agents)})); sys.exit(0)
if script == "finalize_panel.py":
    out = pathlib.Path(args[0]); assert len(args) == 1, args       # a range output: no --list
    if once("FAKE_FINFAIL"):
        sys.exit(4)
    for f in [out / "results.json", *sorted((out / "ckpt").glob("*.jsonl"))]:
        if f.exists():
            f.with_name(f.name + ".gz").write_bytes(gzip.compress(f.read_bytes(), mtime=0)); f.unlink()
    (out / "finalized.json").write_text("{}")
    sys.exit(0)
print("fake python: unknown call", sys.argv); sys.exit(9)
'''

FAKES = {
    "pmset": r'''#!/bin/bash
if [ -e "$FAKE_STATE/battery" ]; then echo "Now drawing from 'Battery Power'"; else echo "Now drawing from 'AC Power'"; fi
echo " -InternalBattery-0 (id=1)	90%; charged"
''',
    "pgrep": "#!/bin/bash\n[ -e \"$FAKE_STATE/busy\" ]\n",
    "git": r'''#!/bin/bash
if [[ "$PWD" == */jobs/round29/run ]]; then
  case "$1" in rev-parse) echo "$FAKE_HEAD"; exit 0;; status) [ -n "${FAKE_DIRTY:-}" ] && echo " M scripts/x.py"; exit 0;; esac
fi
exec /usr/bin/git "$@"
''',
}


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class World:
    """A fake Mac home: the job copy (git faked), the deployed panel folder (README step 1), the fakes on PATH."""

    def __init__(self, tmp: Path, **env):
        self.tmp, self.state, self.mac = tmp, tmp / "state", tmp / "mac"
        self.state.mkdir(parents=True)
        bin_ = tmp / "bin"
        bin_.mkdir()
        for name, text in FAKES.items():
            (bin_ / name).write_text(text)
            (bin_ / name).chmod(0o755)
        py = self.mac / "personal_projects/balatro_rl/.venvs/py-rust023/bin/python"
        py.parent.mkdir(parents=True)
        py.write_text(FAKE_PY.replace("{real}", sys.executable))
        py.chmod(0o755)
        self.job = self.mac / "personal_projects/balatro_rl/jobs/round29"
        (self.job / "run").mkdir(parents=True)
        self.dep = self.job / "panel"
        self.dep.mkdir()
        shutil.copy(HERE / "panel_mac.sh", self.dep / "panel_mac.sh")
        for f in ("readoutB.json", "readoutB.receipt.json"):
            shutil.copy(SB / f, self.dep / f)
        self.o = self.job / "out"
        self.out = self.o / f"panel_{TREAT}"
        self.env = {**{k: v for k, v in os.environ.items() if k != "LHF_H2_CHECK"}, "PATH": f"{bin_}:{os.environ['PATH']}",
                    "FAKE_STATE": str(self.state), "FAKE_HEAD": H, "PANEL_SLEEP": "0.05", "HOME": str(self.mac), **env}

    def run(self, wait=True, **env):
        p = subprocess.Popen(["bash", str(self.dep / "panel_mac.sh")], env={**self.env, **env}, cwd=self.tmp)
        return p.wait(timeout=60) if wait else p

    def calls(self) -> list[dict]:
        p = self.state / "calls.jsonl"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def status(self) -> str:
        p = self.o / "panel_status.txt"
        return p.read_text() if p.exists() else ""


def until(cond, timeout=30, what=""):
    t0 = time.time()
    while not cond():
        if time.time() - t0 > timeout:
            raise AssertionError(f"timed out waiting for {what}")
        time.sleep(0.05)


def scripts(w: World) -> list[str]:
    return [c["script"] for c in w.calls()]


def test_full_run_finalizes_lists_sha256_and_a_rerun_does_nothing(tmp_path):
    w = World(tmp_path)
    assert w.run(LHF_H2_CHECK="1") == 0
    assert scripts(w) == ["machine.py", "rust_shop_panel.py", "finalize_panel.py"]
    launch = w.calls()[1]
    assert launch["h2"] is None                                  # the script unset LHF_H2_CHECK before the launch
    a = launch["argv"]
    for flag, value in (("--workers", "12"), ("--chunks", "12"), ("--round29-head", H), ("--arms", TREAT),
                        ("--round29-verdict-sha256", V_SHA), ("--round29-receipt-sha256", RC_SHA),
                        ("--seeds", "300"), ("--seed-offset", "100000"), ("--out", str(w.out))):
        assert a[a.index(flag) + 1] == value, flag
    assert a[a.index("--agents") + 1:a.index("--seeds")] == list(AGENTS)
    assert "--fresh" not in a and "--record" not in a
    assert (w.o / "panel_DONE").exists() and not (w.out / "results.json").exists()
    listed = [x.split()[1] for x in (w.o / f"panel_{TREAT}.sha256").read_text().splitlines()]
    assert {"./results.json.gz", "./manifest.json", "./finalized.json"} <= set(listed)
    assert listed == sorted(listed) and not any(x.endswith(".jsonl") for x in listed)
    subprocess.run(["sha256sum", "-c", "--quiet", str(w.o / f"panel_{TREAT}.sha256")], cwd=w.out, check=True)
    assert "LHF_H2_CHECK was set; unset" in w.status() and "900 of 900 games checkpointed" in w.status()
    assert w.run() == 0 and len(w.calls()) == 3                 # panel_DONE: nothing relaunched or re-finalized
    assert not re.search(r"blind|\bwins?\b|differ|mean", w.status(), re.I)


def test_crash_resumes_into_the_same_out_and_a_finished_out_is_never_relaunched(tmp_path):
    w = World(tmp_path, FAKE_FAIL="1", FAKE_FINFAIL="1")
    assert w.run() == 1 and (w.o / "panel_FAILED").exists()
    assert w.run() == 1 and scripts(w).count("rust_shop_panel.py") == 1   # FAILED blocks a rerun
    (w.o / "panel_FAILED").unlink()
    assert w.run() == 1 and (w.o / "panel_FAILED").exists()             # resumed, then the finalize crash
    runs = [c["argv"] for c in w.calls() if c["script"] == "rust_shop_panel.py"]
    assert len(runs) == 2 and runs[0] == runs[1]                         # the same start into the same out
    (w.o / "panel_FAILED").unlink()
    assert w.run() == 0 and (w.o / "panel_DONE").exists()
    assert scripts(w).count("rust_shop_panel.py") == 2 and scripts(w).count("finalize_panel.py") == 2
    assert "results present; no launch, finalize only" in w.status()


@pytest.mark.parametrize("case", ["head", "dirty", "receipt", "verdict"])
def test_checks_refuse_before_any_launch(tmp_path, case):
    w = World(tmp_path)
    env = {"head": {"FAKE_HEAD": "b" * 40}, "dirty": {"FAKE_DIRTY": "1"}}.get(case, {})
    if case in ("receipt", "verdict"):
        f = w.dep / ("readoutB.receipt.json" if case == "receipt" else "readoutB.json")
        f.write_bytes(f.read_bytes() + b"\n")
    assert w.run(**env) == 1 and (w.o / "panel_FAILED").exists()
    assert w.calls() == [] and "FAILED" in w.status()


def proc_state(pid: int) -> str:
    return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]


def test_power_gate_busy_wait_pause_resume_and_permit(tmp_path):
    w = World(tmp_path, FAKE_HOLD="1")
    (w.state / "battery").write_text("")
    (w.state / "busy").write_text("")
    p = w.run(wait=False)
    until(lambda: (w.o / "panel_WAIT_AC").exists(), what="WAIT_AC")
    assert w.calls() == []                                        # nothing launched on battery
    (w.state / "battery").unlink()
    until(lambda: (w.o / "panel_WAIT_BUSY").exists(), what="WAIT_BUSY")
    assert w.calls() == []                                        # nor while another panel runs
    (w.state / "busy").unlink()
    until(lambda: "rust_shop_panel.py" in scripts(w), what="launch")
    pid = next(c["pid"] for c in w.calls() if c["script"] == "rust_shop_panel.py")
    (w.state / "battery").write_text("")
    until(lambda: "PAUSED" in w.status(), what="pause")
    until(lambda: proc_state(pid) == "T", what="stopped job")     # kill -STOP of the job's process group
    (w.state / "release").write_text("")
    (w.state / "battery").unlink()
    until(lambda: "RESUMED" in w.status(), what="resume")
    assert p.wait(timeout=30) == 0 and (w.o / "panel_DONE").exists()
    w2 = World(tmp_path / "permit")                               # the owner's yes: launch on battery
    (w2.state / "battery").write_text("")
    w2.o.mkdir(parents=True)
    (w2.o / "PERMIT_BATTERY").write_text("")
    assert w2.run() == 0 and "rust_shop_panel.py" in scripts(w2) and (w2.o / "PERMIT_BATTERY").exists()


def test_mac_bash_32_syntax():
    if not shutil.which("ssh") or subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "mac", "true"],
                                                 capture_output=True).returncode:
        pytest.skip("the Mac is not reachable")
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "mac", "/bin/bash -n"],
                       stdin=open(HERE / "panel_mac.sh"), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr


class Reached(Exception):
    pass


@pytest.fixture
def rsp_stubbed(monkeypatch):
    """rust_shop_panel with the Mac's machine and wheel, the launch check off, stopped at the manifest or the record."""
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    import shop22_check as c22
    monkeypatch.setattr(rsp, "round28_machine", lambda: "mac")
    monkeypatch.setattr(rsp, "round29_engine", lambda: dict(c22.PLATFORM_ENGINES["mac"]))
    monkeypatch.setattr(rsp, "round29_launch_check", lambda *a, **k: None)
    monkeypatch.setattr(rsp, "round29_manifest", lambda *a, **k: (_ for _ in ()).throw(Reached()))
    monkeypatch.setattr(rsp, "record_results", lambda *a, **k: (_ for _ in ()).throw(Reached()))
    monkeypatch.setattr(rsp, "ProcessPoolExecutor", lambda *a, **k: (_ for _ in ()).throw(AssertionError("pool")))

    def run(argv, env=None):
        for k in (rss.ROUND29_ADMISSION_ENV, rss.ROUND28_ADMISSION_ENV, "LHF_H2_CHECK", *rsp.SCORER_OVERRIDES):
            monkeypatch.delenv(k, raising=False)
        for k, v in (env or {}).items():
            monkeypatch.setenv(k, v)
        monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", *map(str, argv)])
        try:
            rsp.main()
        except Reached:
            return json.loads(os.environ[rss.ROUND29_ADMISSION_ENV])
        except SystemExit as e:
            return str(e)
        return "returned"
    return run


def test_launch_flags_pass_the_real_parser_and_panel_precheck(tmp_path, rsp_stubbed):
    w = World(tmp_path)
    assert w.run() == 0
    argv = next(c["argv"] for c in w.calls() if c["script"] == "rust_shop_panel.py")
    adm = rsp_stubbed(argv)
    assert adm == {"route": "panel", "pairs": {TREAT: {a: list(PANEL) for a in AGENTS}}}
    assert "H2" in rsp_stubbed(argv, env={"LHF_H2_CHECK": "1"})            # the smoke-only rule refuses it
    bad = list(argv)
    bad[bad.index("--round29-receipt-sha256") + 1] = "0" * 64
    assert "sha256" in rsp_stubbed(bad)


def finalized_out(tmp: Path) -> Path:
    """A finalized range output's results file (the form panel_mac.sh leaves): seed_offset 100000, n 300, 3 copies."""
    out = tmp / f"panel_{TREAT}"
    out.mkdir()
    doc = {"seed_offset": 100000, "n": 300, "thresholds": {}, "results": [
        {"agent": a, "arm": TREAT, "rows": [{"seed": s} for s in PANEL]} for a in AGENTS]}
    raw = json.dumps(doc).encode()
    (out / "results.json.gz").write_bytes(gzip.compress(raw, mtime=0))
    return out


def panel_receipt(tmp: Path, results_sha: str) -> tuple[Path, str]:
    p = tmp / "panel_check.receipt.json"
    p.write_text(json.dumps({"tool": "round29_check receipt", "gate": "panel", "status": "PASS", "build_head": H,
                             "binds": {"verdict_sha256": V_SHA, "results_sha256": results_sha}}))
    return p, sha(p)


def export_argv(results: Path, rc: Path, rc_sha: str) -> list:
    """README step 6, verbatim but for the paths."""
    return ["--agents", *AGENTS, "--arms", TREAT, "--seeds", 300, "--seed-offset", 100000, "--record",
            "--record-from", results, "--round29-head", H, "--round29-verdict", SB / "readoutB.json",
            "--round29-verdict-sha256", V_SHA, "--round29-receipt", rc, "--round29-receipt-sha256", rc_sha,
            "--entry", "NN; descriptive panel row of the Round 29 treatment, played on the Mac at e1bb69cf9"]


def test_readme_export_passes_the_record_precheck_on_the_finalized_bytes_only(tmp_path, rsp_stubbed):
    data = ROOT / "data/jackdaw_0.2.3"
    before = {f: sha(data / f) for f in ("eval_summary.csv", "eval_histogram.csv", "per_seed.csv")}
    folders = sorted((data / "shop_baseline").glob(f"*+shop{TREAT}"))
    out = finalized_out(tmp_path)
    gz = out / "results.json.gz"
    rc = panel_receipt(tmp_path, sha(gz))
    adm = rsp_stubbed(export_argv(gz, *rc))
    assert adm == {"route": "panel", "pairs": {TREAT: {a: list(PANEL) for a in AGENTS}}}   # reached record_results
    plain = out / "results.json"                                 # the same document, uncompressed
    plain.write_bytes(gzip.decompress(gz.read_bytes()))
    assert "not a PASS panel receipt" in rsp_stubbed(export_argv(plain, *rc))
    rc2 = tmp_path / "plain"
    rc2.mkdir()
    rc_plain = panel_receipt(rc2, sha(plain))                     # a check run before finalization binds results.json
    assert "not a PASS panel receipt" in rsp_stubbed(export_argv(gz, *rc_plain))
    import shop22_check as c22
    assert c22._out_files(out)[0].name == "results.json"         # with both present the checker reads results.json
    assert before == {f: sha(data / f) for f in before}
    assert sorted((data / "shop_baseline").glob(f"*+shop{TREAT}")) == folders


def test_readme_panel_check_passes_the_checker_parser(tmp_path, capsys):
    import round29_check as r29c
    empty = tmp_path / f"panel_{TREAT}"
    empty.mkdir()
    a = ["panel", "--panel", str(empty), "--verdict", str(SB / "readoutB.json"), "--verdict-sha256", V_SHA,
         "--build-head", H, "--out", str(tmp_path / "panel_check.json")]
    capsys.readouterr()
    assert r29c.main(a) == 2 and "no results.json" in capsys.readouterr().out
    a[a.index("--verdict-sha256") + 1] = "0" * 64
    assert r29c.main(a) == 2 and "sha256" in capsys.readouterr().out
