"""shop10 lane, production launcher and smoke harness (plan notes/decisions/rust_port/shop09_next_plan.md sections 3,
4.1 and 6; Sol r3 finding 6), with stub children: no real training, no real gate check, no nohup or caffeinate.

The lane (scripts/shop10_mac_lanes.sh) runs from a copy in a temporary tree. Its PY is a stub that sends the trainer,
the gate checks and the drift readout to fakes, and runs everything else on this interpreter with a fake balatro_native
and a fake jackdaw version first on PYTHONPATH. `sleep` is a stub on PATH, so the lane's 60 s polls take 0.05 s. The fake
trainer writes what the real one writes: the run folder, the manifest (milestone_anchor, recoveries appended only after
the "load"), milestone checkpoints at anchor + k x 50,000 with their sidecars, and final.zip at C + B x ceil((T - C) / B),
with B = the start zip's n_steps x the --n-envs.

The launcher (notes/decisions/rust_port/shop10/build/launch_mac.sh) refuses its overrides before anything else, so
those tests are hermetic. Its preflight tests need the real shop10 module (a6471310): they run a clone of this
repository as the production run clone under a temporary HOME, with stub nohup and caffeinate and a stub lane, and are
skipped (with the reason) on any other interpreter.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LANE = ROOT / "scripts/shop10_mac_lanes.sh"
LAUNCHER = ROOT / "notes/decisions/rust_port/shop10/build/launch_mac.sh"
SMOKE = ROOT / "notes/decisions/rust_port/shop10/build/smoke_lanes.sh"
JD = "0.2.3+scoreapi.597d581"
MODULE = "a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061"
STARTS = {1: 3_003_392, 2: 3_002_992, 3: 3_003_392}
B = 2560
OVERRIDES = ("LANE_STEPS", "GATE_EVERY", "NENVS", "TORCH_THREADS", "NATIVE_THREADS", "ALLOW_RESTART", "RECOVER")

FAKE_TRAINER = r'''
import hashlib, json, math, os, sys, zipfile
from pathlib import Path
a = sys.argv[1:]
def opt(n, d=None):
    return a[a.index(n) + 1] if n in a else d
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(a) + "\n")
out = Path(os.environ["FAKE_RUNS"]) / opt("--run-name")
T = int(opt("--timesteps"))
n_envs = int(opt("--n-envs"))
def data(p):
    return json.loads(zipfile.ZipFile(p).read("data"))
def save(p, n, src):
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("data", json.dumps({"num_timesteps": n, "n_steps": src["n_steps"], "n_envs": n_envs}))
def write(p, obj):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj))
    tmp.replace(p)
rec = {"args": {"obs_version": opt("--obs-version", "v1"), "timesteps": T, "resume": opt("--resume"),
                "init_from": opt("--init-from")}}
if opt("--init-from"):
    out.mkdir()                                       # the real trainer refuses an existing folder too
    src = data(opt("--init-from"))
    m = dict(rec, milestone_anchor=src["num_timesteps"])
    write(out / "manifest.json", m)
else:
    m = json.loads((out / "manifest.json").read_text())
    was = m["args"].get("obs_version", "v1")
    if was != rec["args"]["obs_version"]:
        sys.exit(f"--resume: the run was launched with obs version {was}")
    if os.environ.get("FAKE_FAIL_BEFORE_LOAD"):
        sys.exit("fake: died before the load")
    src = data(opt("--resume"))
    r = opt("--resume")
    m.setdefault("recoveries", []).append(dict(rec, checkpoint={"path": r, "sha256": hashlib.sha256(open(r, "rb").read()).hexdigest(),
                                                               "num_timesteps": src["num_timesteps"]}))
    write(out / "manifest.json", m)
anchor, c = m["milestone_anchor"], src["num_timesteps"]
final = c + src["n_steps"] * n_envs * math.ceil((T - c) / (src["n_steps"] * n_envs))
crash = int(os.environ.get("FAKE_CRASH_AFTER", "0"))
(out / "ckpt").mkdir(exist_ok=True)
nxt = anchor + ((c - anchor) // 50000 + 1) * 50000
while nxt <= final:
    save(out / "ckpt" / f"ppo_{nxt}_steps.zip", nxt, src)
    (out / "ckpt" / f"ppo_{nxt}_steps.json").write_text(json.dumps({"milestone": nxt, "num_timesteps": nxt, "anchor": anchor, "updates": []}))
    if crash and nxt >= crash:
        sys.exit("fake: crashed after a checkpoint")
    nxt += 50000
save(out / "final.zip", final, src)
print(f"done: fake to {final}")
'''

FAKE_CHECKS = r'''
import json, os, sys
a = sys.argv[1:]
with open(os.environ["FAKE_CHECKS_LOG"], "a") as f:
    f.write(json.dumps(a) + "\n")
spec = os.environ.get("FAKE_FIRE", "")
if spec:
    cmd, token = spec.split(":", 1)
    if a[0] == cmd and token in " ".join(a[1:]):
        print(json.dumps({"check": a[0], "fired": ["fake"]}))
        sys.exit(int(os.environ.get("FAKE_FIRE_RC", "3")))
print(json.dumps({"check": a[0], "fired": []}))
'''


def _zip(path: Path, num: int, n_steps: int = 512, n_envs: int = 5) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("data", json.dumps({"num_timesteps": num, "n_steps": n_steps, "n_envs": n_envs}))


def _data(path: Path) -> dict:
    return json.loads(zipfile.ZipFile(path).read("data"))


def _exe(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)
    return path


def _clean_env() -> dict:
    return {k: v for k, v in os.environ.items() if k not in OVERRIDES + ("DRY", "PYTHONPATH")}


class Lane:
    """A temporary tree holding a copy of the lane, the stubs and fake start models."""

    def __init__(self, tmp: Path, n_steps: int = 512):
        self.root = tmp / "root"
        (self.root / "scripts").mkdir(parents=True)
        shutil.copy(LANE, self.root / "scripts/shop10_mac_lanes.sh")
        fake = tmp / "fake"
        pkg = fake / "pkgs/balatro_native"
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text("")
        (pkg / "_native.py").write_text("# fake shop10 module\n")
        dist = fake / f"pkgs/jackdaw-{JD}.dist-info"
        dist.mkdir()
        (dist / "METADATA").write_text(f"Metadata-Version: 2.1\nName: jackdaw\nVersion: {JD}\n")
        (fake / "fake_trainer.py").write_text(FAKE_TRAINER)
        (fake / "fake_checks.py").write_text(FAKE_CHECKS)
        self.py = _exe(fake / "py", f'''#!/bin/bash
case "$1" in
  scripts/train_ppo_baseline.py) shift; exec "{sys.executable}" "{fake}/fake_trainer.py" "$@" ;;
  scripts/shop02_checks.py) shift; exec "{sys.executable}" "{fake}/fake_checks.py" "$@" ;;
  scripts/hand_drift.py) exit 0 ;;
esac
exec "{sys.executable}" "$@"
''')
        _exe(tmp / "bin/sleep", "#!/bin/sh\nexec /bin/sleep 0.05\n")
        self.bin = tmp / "bin"
        self.module = hashlib.sha256((pkg / "_native.py").read_bytes()).hexdigest()
        self.runs = self.root / f"runs/jackdaw_{JD}"
        for k, s in STARTS.items():
            _zip(self.runs / f"shop04c_s{k}/final.zip", s, n_steps=n_steps)
        self.trainer_log = tmp / "trainer.jsonl"
        self.checks_log = tmp / "checks.jsonl"
        self.fake_pkgs = fake / "pkgs"

    def run(self, k: int = 1, **extra) -> subprocess.CompletedProcess:
        env = {**_clean_env(), "PATH": f"{self.bin}:{os.environ['PATH']}", "PYTHONPATH": str(self.fake_pkgs),
               "PY": str(self.py), "MODULE_SHA256": self.module, "LANE_STEPS": "102400", "GATE_EVERY": "50000",
               "FAKE_RUNS": str(self.runs), "FAKE_LOG": str(self.trainer_log), "FAKE_CHECKS_LOG": str(self.checks_log)}
        env.update({key: str(v) for key, v in extra.items()})
        return subprocess.run(["bash", str(self.root / "scripts/shop10_mac_lanes.sh"), "shop10v", str(k)],
                              cwd=self.root, env=env, capture_output=True, text=True, timeout=180)

    def trainer_calls(self) -> list[list[str]]:
        return [json.loads(x) for x in self.trainer_log.read_text().splitlines()] if self.trainer_log.exists() else []

    def check_calls(self) -> list[list[str]]:
        return [json.loads(x) for x in self.checks_log.read_text().splitlines()] if self.checks_log.exists() else []

    def lane_log(self) -> str:
        p = self.root / "logs/shop10/shop10v_lanes.log"
        return p.read_text() if p.exists() else ""


@pytest.fixture
def lane(tmp_path):
    return Lane(tmp_path)


def _passes(lane: Lane, k: int) -> set[str]:
    return {p.name for p in (lane.runs / f"shop10v_s{k}.gates").glob("*")}


# --- the lane ---------------------------------------------------------------------------------------------------------

def test_a_fresh_copy_trains_on_v2_and_passes_every_gate(lane):
    r = lane.run(1)
    assert r.returncode == 0, r.stderr + lane.lane_log()
    s = STARTS[1]
    want = {f"{g}_s1_{t}.pass" for t in (s + 50_000, s + 100_000) for g in ("untrunk", "health", "stop")}
    assert want | {"untrunk_s1_final.pass", "lane_done"} <= _passes(lane, 1)
    (call,) = lane.trainer_calls()
    assert call[call.index("--obs-version") + 1] == "v2" and call[call.index("--init-from") + 1].endswith("shop04c_s1/final.zip")
    assert call[call.index("--timesteps") + 1] == str(s + 102_400) and call[call.index("--n-envs") + 1] == "5"
    assert _data(lane.runs / "shop10v_s1/final.zip")["num_timesteps"] == s + 102_400
    stops = [c for c in lane.check_calls() if c[0] == "stop"]
    assert stops and all(c[-2:] == ["--s2-noswap", "control"] for c in stops)
    assert (lane.root / "logs/shop10/checks.jsonl").exists() and not (lane.root / "logs/shop08").exists()
    assert not (lane.runs / "shop10v_s1.lock").exists() and not (lane.runs / "shop10v_s1.recovery_attempt").exists()
    final = [c for c in stops if c[2] == str(s + 102_400)]                    # the final S1-S3 readout, at TOTAL
    assert len(final) == 1 and final[0][3] == str(s)
    rec = (lane.runs / "shop10v_s1.gates/stop_s1_final.readout").read_text().splitlines()
    assert rec[-1] == "exit 0" and json.loads(rec[-2]) == {"check": "stop", "fired": []}


@pytest.mark.parametrize("rc", [3, 2])
def test_the_final_stop_readout_is_recorded_and_never_stops_the_copy(lane, rc):
    """Spec 4 of review-diff r1: the final S1-S3 check is a mandatory readout. Whatever it returns (3: a rule fired;
    2: a broken check), the lane records the output and the exit code in the gates folder and finishes the copy; stage
    two (shop10_check.py finals) judges the record."""
    total = STARTS[1] + 102_400
    r = lane.run(1, FAKE_FIRE=f"stop:{total}", FAKE_FIRE_RC=rc)
    assert r.returncode == 0, r.stderr + lane.lane_log()
    rec = (lane.runs / "shop10v_s1.gates/stop_s1_final.readout").read_text().splitlines()
    assert rec[-1] == f"exit {rc}" and json.loads(rec[-2])["fired"] == ["fake"]
    assert "lane_done" in _passes(lane, 1) and not list(lane.runs.glob("shop10v_gate_*.fired"))
    assert not list(lane.runs.glob("shop10v_s1_stopped_*")) and f"final S1-S3 readout (not a gate): exit {rc}" in lane.lane_log()


def _crash(lane: Lane, k: int = 1) -> int:
    c = STARTS[k] + 50_000
    r = lane.run(k, FAKE_CRASH_AFTER=c)
    assert r.returncode == 1 and "no checkpoint at required milestone" in lane.lane_log()
    assert not (lane.runs / f"shop10v_s{k}/final.zip").exists()
    return c


def test_one_recovery_succeeds_and_a_second_attempt_is_refused(lane):
    c = _crash(lane, 2)
    r = lane.run(2)
    assert r.returncode == 1 and "interrupted" in lane.lane_log()          # no recovery without RECOVER=1
    r = lane.run(2, RECOVER=1)
    assert r.returncode == 0, r.stderr + lane.lane_log()
    calls = lane.trainer_calls()
    assert len(calls) == 2 and calls[1][calls[1].index("--obs-version") + 1] == "v2"
    assert calls[1][calls[1].index("--resume") + 1] == f"runs/jackdaw_{JD}/shop10v_s2/ckpt/ppo_{c}_steps.zip"
    attempt = (lane.runs / "shop10v_s2.recovery_attempt").read_text()
    assert f"num_timesteps {c}" in attempt and "recoveries_before 0" in attempt
    assert attempt.split(" complete_milestones ")[1].split()[0].split(",")[-1] == str(c)   # the latest complete milestone
    rec = json.loads((lane.runs / "shop10v_s2.recovery_reconciled").read_text())
    assert rec["checkpoint"]["num_timesteps"] == c and rec["manifest_recovery_index"] == 0 and rec["obs_version"] == "v2"
    m = json.loads((lane.runs / "shop10v_s2/manifest.json").read_text())
    assert len(m["recoveries"]) == 1 and m["milestone_anchor"] == STARTS[2]
    T = STARTS[2] + 102_400
    assert _data(lane.runs / "shop10v_s2/final.zip")["num_timesteps"] == c + B * math.ceil((T - c) / B) == STARTS[2] + 103_760
    assert "lane_done" in _passes(lane, 2)
    r = lane.run(2, RECOVER=1)                                               # finished copy: still refused, not "done: skip"
    assert r.returncode != 0 and "plan section 6" in r.stderr
    assert len(lane.trainer_calls()) == 2


def test_a_first_attempt_that_dies_before_the_load_uses_the_allowance(lane):
    _crash(lane, 1)
    r = lane.run(1, RECOVER=1, FAKE_FAIL_BEFORE_LOAD=1)
    assert r.returncode == 1 and "before the trainer's load" in r.stderr
    assert (lane.runs / "shop10v_s1.recovery_attempt").exists()
    assert not (lane.runs / "shop10v_s1.recovery_reconciled").exists()
    assert "recoveries" not in json.loads((lane.runs / "shop10v_s1/manifest.json").read_text())
    assert not (lane.runs / "shop10v_s1.lock").exists()
    n = len(lane.trainer_calls())
    r = lane.run(1, RECOVER=1)
    assert r.returncode != 0 and "plan section 6" in r.stderr and len(lane.trainer_calls()) == n


def test_a_manifest_that_already_records_a_recovery_is_refused_before_the_attempt(lane):
    """Spec 3 of review-diff r1: one recovery per copy. A manifest with a recovery entry but no attempt file (a hand-run
    resume) refuses before the lane writes an attempt file or spawns the trainer."""
    c = _crash(lane, 2)
    mp = lane.runs / "shop10v_s2/manifest.json"
    m = json.loads(mp.read_text())
    m["recoveries"] = [{"args": {"obs_version": "v2"}, "checkpoint": {"num_timesteps": c}}]
    mp.write_text(json.dumps(m))
    n = len(lane.trainer_calls())
    r = lane.run(2, RECOVER=1)
    assert r.returncode == 1 and "already records 1 recoveries" in r.stderr and "plan section 6" in r.stderr
    assert not (lane.runs / "shop10v_s2.recovery_attempt").exists() and len(lane.trainer_calls()) == n
    assert not (lane.runs / "shop10v_s2.lock").exists()


def test_a_dry_recovery_writes_no_attempt_file(lane):
    c = _crash(lane, 3)
    r = lane.run(3, RECOVER=1, DRY=1)
    assert r.returncode == 0
    assert f"next recover shop10v_s3: --resume runs/jackdaw_{JD}/shop10v_s3/ckpt/ppo_{c}_steps.zip" in r.stdout
    assert "--obs-version v2" in r.stdout
    assert not (lane.runs / "shop10v_s3.recovery_attempt").exists() and not (lane.runs / "shop10v_s3.lock").exists()


def test_recover_with_nothing_to_recover_is_refused(lane):
    r = lane.run(1, RECOVER=1)
    assert r.returncode == 1 and "RECOVER=1 but the copy is fresh" in r.stderr
    assert not lane.trainer_calls() and not (lane.runs / "shop10v_s1.recovery_attempt").exists()


@pytest.mark.parametrize("n_steps, nenvs", [(256, 5), (512, 4)])
def test_a_loaded_rollout_other_than_2560_stops_the_copy(tmp_path, n_steps, nenvs):
    lane = Lane(tmp_path, n_steps=n_steps)
    r = lane.run(1, NENVS=nenvs)
    m = STARTS[1] + 50_000
    assert r.returncode == 0, r.stderr + lane.lane_log()                     # a stop, as a fired gate
    assert (lane.runs / f"shop10v_gate_rollout_s1_{m}.fired").exists()
    assert (lane.runs / f"shop10v_s1_stopped_{m}").is_dir() and not (lane.runs / "shop10v_s1").exists()
    assert "lane_done" not in {p.name for p in (lane.runs / f"shop10v_s1_stopped_{m}.gates").glob("*")}
    assert not any(c[0] == "untrunk" for c in lane.check_calls())             # refused before its gates
    r = lane.run(1)                                                           # the fired gate keeps the lane stopped
    assert r.returncode == 0 and "present: stop" in lane.lane_log() and len(lane.trainer_calls()) == 1


def test_a_recovery_from_a_checkpoint_with_another_rollout_is_refused_before_the_attempt(lane):
    c = _crash(lane, 1)
    _zip(lane.runs / f"shop10v_s1/ckpt/ppo_{c}_steps.zip", c, n_steps=256)
    r = lane.run(1, RECOVER=1)
    assert r.returncode == 0 and (lane.runs / f"shop10v_gate_rollout_s1_{c}.fired").exists()
    assert not (lane.runs / "shop10v_s1.recovery_attempt").exists() and len(lane.trainer_calls()) == 1


@pytest.mark.parametrize("spec, where", [("untrunk:ppo_{m}_steps", "{m}"), ("health:{m}", "{m}"), ("stop:{m}", "{m}"),
                                          ("untrunk:shop10v_s1/final.zip", "final")])
def test_a_failing_gate_check_stops_the_copy(lane, spec, where):
    m = STARTS[1] + 50_000
    spec, where = spec.format(m=m), where.format(m=m)
    r = lane.run(1, FAKE_FIRE=spec)
    assert r.returncode == 0, r.stderr + lane.lane_log()
    assert list(lane.runs.glob("shop10v_gate_*.fired")) and (lane.runs / f"shop10v_s1_stopped_{where}").is_dir()
    assert "seed stopped" in lane.lane_log() and not (lane.runs / "shop10v_s1.lock").exists()


def test_a_broken_gate_check_ends_the_lane_without_a_pass(lane):
    m = STARTS[1] + 50_000
    r = lane.run(1, FAKE_FIRE=f"health:{m}", FAKE_FIRE_RC=2)
    assert r.returncode == 1 and f"check health_s1_{m} broken" in lane.lane_log()
    assert f"health_s1_{m}.pass" not in _passes(lane, 1) and "lane_done" not in _passes(lane, 1)


def test_the_lane_refuses_a_module_other_than_the_pin(lane):
    r = lane.run(1, MODULE_SHA256="0" * 64)
    assert r.returncode == 2 and "refuse to start" in r.stdout and not lane.trainer_calls()


# --- the production launcher: entry refusals (hermetic) --------------------------------------------------------------

def _stub_bin(tmp: Path) -> Path:
    b = tmp / "bin"
    _exe(b / "caffeinate", '#!/bin/bash\necho "caffeinate $*" >> "$STUB_MARK"\nshift\nexec "$@"\n')
    _exe(b / "nohup", '#!/bin/bash\necho "nohup" >> "$STUB_MARK"\nexec "$@"\n')
    return b


@pytest.mark.parametrize("cmd", [["start"], ["recover", "1"]])
@pytest.mark.parametrize("var", OVERRIDES)
def test_the_launcher_refuses_every_override_before_anything_else(tmp_path, var, cmd):
    mark = tmp_path / "children"
    env = {**_clean_env(), "HOME": str(tmp_path / "home"), "PATH": f"{_stub_bin(tmp_path)}:{os.environ['PATH']}",
           "STUB_MARK": str(mark), var: "1", "DRY": "1"}
    r = subprocess.run(["bash", str(LAUNCHER), "deadbeef", *cmd], env=env, capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 2 and f"refuse: {var} is set" in r.stderr
    assert not mark.exists() and not (tmp_path / "home").exists()


@pytest.mark.parametrize("args", [["start", "4"], ["start", "1", "1"], ["recover"], ["recover", "1", "2"], ["go"]])
def test_the_launcher_refuses_bad_copies_and_commands(tmp_path, args):
    env = {**_clean_env(), "HOME": str(tmp_path / "home")}
    r = subprocess.run(["bash", str(LAUNCHER), "deadbeef", *args], env=env, capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 2


@pytest.mark.parametrize("var", OVERRIDES)
def test_the_smoke_harness_refuses_overrides_too(tmp_path, var):
    env = {**_clean_env(), "HOME": str(tmp_path / "home"), var: "1"}
    r = subprocess.run(["bash", str(SMOKE), "start"], env=env, capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 2 and f"refuse: {var} is set" in r.stderr


def test_the_smoke_harness_runs_only_under_shop10_work(tmp_path):
    tree = tmp_path / "elsewhere"
    dst = tree / "notes/decisions/rust_port/shop10/build/smoke_lanes.sh"
    dst.parent.mkdir(parents=True)
    shutil.copy(SMOKE, dst)
    env = {**_clean_env(), "HOME": str(tmp_path / "home")}
    r = subprocess.run(["bash", str(dst), "start"], env=env, capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 1 and "only in a clone under" in r.stderr


# --- the production launcher: preflight on a run clone (needs the real shop10 module) --------------------------------

def _real_module() -> str | None:
    try:
        from balatro_native import _native
    except Exception:
        return None
    return hashlib.sha256(Path(_native.__file__).read_bytes()).hexdigest()


needs_module = pytest.mark.skipif(_real_module() != MODULE,
                                  reason="launcher preflight tests need the shop10 module a6471310 (run on the Mac module venv)")

STUB_LANE = '#!/bin/bash\nenv > "logs/shop10/stub_lane_$K.env"\necho "stub lane $*"\nexit "${STUB_RC:-0}"\n'


def _git(cwd: Path, *a: str) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


class Prod:
    """A production run clone under a temporary HOME: this repository at HEAD, plus the working-tree launcher, a stub
    lane, fake start models with their hashes in shop05/start_models.sha256 and a freeze file, committed as FROZEN."""

    def __init__(self, tmp: Path, freeze: bool = True):
        self.home = tmp / "home"
        self.clone = self.home / "jru/shop10_run"
        self.clone.parent.mkdir(parents=True)
        subprocess.run(["git", "clone", "-q", "--shared", str(ROOT), str(self.clone)], check=True)
        launcher = self.clone / "notes/decisions/rust_port/shop10/build/launch_mac.sh"
        launcher.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(LAUNCHER, launcher)
        _exe(self.clone / "scripts/shop10_mac_lanes.sh", STUB_LANE)
        self.runs = self.clone / f"runs/jackdaw_{JD}"
        lines = []
        for k, s in STARTS.items():
            _zip(self.runs / f"shop04c_s{k}/final.zip", s)
            lines.append(f"{hashlib.sha256((self.runs / f'shop04c_s{k}/final.zip').read_bytes()).hexdigest()}  runs/jackdaw_{JD}/shop04c_s{k}/final.zip")
        for k in STARTS:
            p = self.clone / f"runs/jackdaw_0.2.3/drift_states/s{k}.npz"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(f"drift {k}".encode())
            lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  runs/jackdaw_0.2.3/drift_states/s{k}.npz")
        (self.clone / "notes/decisions/rust_port/shop05/start_models.sha256").write_text("\n".join(lines) + "\n")
        fz = self.clone / "notes/decisions/rust_port/shop10/freeze.sha256"
        if freeze:
            fz.write_text("".join(f"{hashlib.sha256((self.clone / f).read_bytes()).hexdigest()}  {f}\n"
                                  for f in ("scripts/shop10_mac_lanes.sh", "notes/decisions/rust_port/shop10/build/launch_mac.sh")))
        elif fz.exists():
            fz.unlink()
        _git(self.clone, "add", "-A")
        _git(self.clone, "commit", "-qm", "test freeze")
        self.frozen = _git(self.clone, "rev-parse", "HEAD")
        _exe(self.home / "jru/shop10_work/module/venv/bin/python", f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
        self.bin = _stub_bin(tmp)
        self.mark = tmp / "children"

    def run(self, *args: str, frozen: str | None = None, launcher: Path | None = None, **extra) -> subprocess.CompletedProcess:
        """Runs the production clone's own launcher (the only copy allowed, Sol code r1 finding 1) unless `launcher`."""
        env = {**_clean_env(), "HOME": str(self.home), "PATH": f"{self.bin}:{os.environ['PATH']}", "STUB_MARK": str(self.mark)}
        env.update({k: str(v) for k, v in extra.items()})
        own = self.clone / "notes/decisions/rust_port/shop10/build/launch_mac.sh"
        return subprocess.run(["bash", str(launcher or own), frozen or self.frozen, *args], env=env, capture_output=True,
                              text=True, cwd=self.home, timeout=120)

    def logs(self) -> Path:
        return self.clone / "logs/shop10"

    def wait_status(self, n: int, timeout: float = 30) -> list[str]:
        t0 = time.time()
        while time.time() - t0 < timeout:
            st = sorted(self.logs().glob("lane_*.status"))
            if len(st) == n and all(p.read_text().startswith("exit ") for p in st):
                return [p.read_text() for p in st]
            time.sleep(0.2)
        raise AssertionError(f"lanes did not finish: {[p.read_text() for p in self.logs().glob('lane_*.status')]}")


@pytest.fixture
def prod(tmp_path):
    return Prod(tmp_path)


FIXED = "LANE_STEPS=1000000 GATE_EVERY=250000 NENVS=5 TORCH_THREADS=2 NATIVE_THREADS=4"


@needs_module
def test_dry_start_runs_every_check_and_starts_no_child(prod):
    r = prod.run("start", DRY=1)
    assert r.returncode == 0, r.stderr
    for k in (1, 2, 3):
        assert f"DRY lane {k}: env " in r.stdout
    assert FIXED in r.stdout and "RECOVER=1" not in r.stdout and "DRY: every check passed" in r.stdout
    assert "physical cores" in r.stdout.lower() or "workers" in r.stdout.lower()   # scripts/machine.py printed
    assert not prod.mark.exists()
    assert not list(prod.logs().glob("lane_*")) and not (prod.logs() / "launch.txt").exists()
    assert not (prod.logs() / "launch.lock").exists() and not list(prod.runs.glob("shop10v_*"))


@needs_module
@pytest.mark.parametrize("dry", ["", "1"])
def test_a_launcher_copy_outside_the_production_clone_refuses(prod, tmp_path, dry):
    """Sol code r1 finding 1: an edited (or stale) launcher elsewhere cannot start lanes against a clean frozen clone."""
    stale = tmp_path / "elsewhere" / "launch_mac.sh"
    stale.parent.mkdir()
    stale.write_text(LAUNCHER.read_text().replace(FIXED, FIXED.replace("LANE_STEPS=1000000", "LANE_STEPS=102400")))
    for launcher in (stale, LAUNCHER):                  # the edited copy, and the repo's unedited copy outside the clone
        r = prod.run("start", launcher=launcher, **({"DRY": dry} if dry else {}))
        assert r.returncode != 0 and "not the production clone's" in r.stderr, r.stderr
        assert not prod.mark.exists() and not list(prod.runs.glob("shop10v_*"))
        assert not (prod.logs() / "launch.lock").exists() and not list(prod.logs().glob("lane_*"))
    assert prod.run("start", DRY=1).returncode == 0     # the clone's own copy still passes


@needs_module
def test_start_launches_three_lanes_with_the_fixed_values(prod):
    r = prod.run("start")
    assert r.returncode == 0, r.stderr
    status = prod.wait_status(3)
    assert all(s.startswith("exit 0 ") for s in status)
    assert len(prod.mark.read_text().splitlines()) == 6                     # 3 x nohup + 3 x caffeinate -i
    for k in (1, 2, 3):
        env = dict(line.split("=", 1) for line in (prod.logs() / f"stub_lane_{k}.env").read_text().splitlines() if "=" in line)
        assert {key: env.get(key) for key in ("LANE_STEPS", "GATE_EVERY", "NENVS", "TORCH_THREADS", "NATIVE_THREADS")} == \
            dict(x.split("=") for x in FIXED.split())
        assert "RECOVER" not in env and "DRY" not in env and "ALLOW_RESTART" not in env
        assert env["MODULE_SHA256"] == MODULE and env["PY"].endswith("jru/shop10_work/module/venv/bin/python")
        (out,) = prod.logs().glob(f"lane_{k}_*.out")
        assert out.read_text().strip().endswith("LANE_EXIT 0")
    assert "launch " in (prod.logs() / "launch.txt").read_text()


@needs_module
def test_a_lane_exit_code_reaches_its_status_file(prod):
    assert prod.run("start", "1", STUB_RC=1).returncode == 0
    (s,) = prod.wait_status(1)
    assert s.startswith("exit 1 ")


@needs_module
@pytest.mark.parametrize("artefact", ["", ".gates", ".lock", ".recovery_attempt", ".recovery_reconciled", "_stopped_3052992"])
def test_start_refuses_a_copy_that_is_not_fresh(prod, artefact):
    p = prod.runs / f"shop10v_s2{artefact}"
    if artefact in ("", ".gates", ".lock") or artefact.startswith("_stopped"):
        p.mkdir()
    else:
        p.write_text("x")
    r = prod.run("start", DRY=1)
    assert r.returncode == 1 and "copy 2 is not fresh" in r.stderr and not prod.mark.exists()
    assert prod.run("start", "1", "3", DRY=1).returncode == 0                # the other copies are fresh


@needs_module
def test_start_refuses_after_a_fired_gate(prod):
    (prod.runs / "shop10v_gate_untrunk_s1_3253392.fired").write_text("x")
    r = prod.run("start", DRY=1)
    assert r.returncode == 1 and "gate has fired" in r.stderr


def _ckpt(prod: Prod, k: int, m: int) -> None:
    d = prod.runs / f"shop10v_s{k}/ckpt"
    _zip(d / f"ppo_{m}_steps.zip", m)
    (d / f"ppo_{m}_steps.json").write_text(json.dumps({"milestone": m, "num_timesteps": m, "anchor": STARTS[k]}))


@needs_module
def test_recover_needs_a_checkpoint_and_no_final(prod):
    r = prod.run("recover", "2", DRY=1)
    assert r.returncode == 1 and "has no finished checkpoint" in r.stderr
    _ckpt(prod, 2, STARTS[2] + 50_000)
    _ckpt(prod, 2, STARTS[2] + 100_000)
    r = prod.run("recover", "2", DRY=1)
    assert r.returncode == 0, r.stderr
    assert f"ppo_{STARTS[2] + 100_000}_steps.zip" in r.stdout
    lanes = [x for x in r.stdout.splitlines() if x.startswith("DRY lane")]
    assert len(lanes) == 1 and lanes[0].startswith("DRY lane 2:") and "RECOVER=1" in lanes[0] and FIXED in lanes[0]
    assert not prod.mark.exists()
    r = prod.run("recover", "2")
    assert r.returncode == 0, r.stderr
    prod.wait_status(1)
    env = (prod.logs() / "stub_lane_2.env").read_text().splitlines()
    assert "RECOVER=1" in env and "LANE_STEPS=1000000" in env
    _zip(prod.runs / "shop10v_s2/final.zip", STARTS[2] + 1_000_960)
    r = prod.run("recover", "2", DRY=1)
    assert r.returncode == 1 and "has final.zip" in r.stderr


@needs_module
def test_recover_refuses_a_second_attempt(prod):
    _ckpt(prod, 1, STARTS[1] + 50_000)
    (prod.runs / "shop10v_s1.recovery_attempt").write_text("attempt earlier\n")
    r = prod.run("recover", "1", DRY=1)
    assert r.returncode == 1 and "plan section 6" in r.stderr and not prod.mark.exists()


@needs_module
def test_recover_refuses_a_running_lane(prod):
    _ckpt(prod, 1, STARTS[1] + 50_000)
    (prod.runs / "shop10v_s1.lock").mkdir()
    r = prod.run("recover", "1", DRY=1)
    assert r.returncode == 1 and "is locked" in r.stderr


@needs_module
def test_preflight_refuses_the_wrong_commit(prod):
    r = prod.run("start", DRY=1, frozen=_git(prod.clone, "rev-parse", "HEAD~1"))
    assert r.returncode == 1 and "is not the frozen commit" in r.stderr


@needs_module
def test_preflight_refuses_a_dirty_checkout(prod):
    (prod.clone / "scripts/stray.py").write_text("")
    r = prod.run("start", DRY=1)
    assert r.returncode == 1 and "checkout not clean" in r.stderr


@needs_module
def test_preflight_refuses_a_changed_start_model(prod):
    _zip(prod.runs / "shop04c_s3/final.zip", 1)
    r = prod.run("start", DRY=1)
    assert r.returncode == 1 and "start models or drift states differ" in r.stderr


@needs_module
def test_preflight_refuses_a_foreign_run_folder_entry(prod):
    (prod.runs / "shop08c_s1").mkdir()
    r = prod.run("start", DRY=1)
    assert r.returncode == 1 and "holds shop08c_s1" in r.stderr


@needs_module
def test_preflight_refuses_a_missing_freeze_file(tmp_path):
    prod = Prod(tmp_path, freeze=False)
    r = prod.run("start", DRY=1)
    assert r.returncode == 1 and "missing or empty" in r.stderr
