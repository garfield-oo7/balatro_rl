"""shop26 Stage C1 training lane (scripts/shop26c_mac_lanes.sh; prereg shop26/stageC_prereg.md sections 2 and 6, plan
shop26_plan.md section 4), with stub children: no real training, no real gate check.

The lane runs from a copy in a temporary tree, as tests/test_shop10_lanes.py runs shop10's: its PY is a stub that sends
the trainer and the gate checks to fakes, the seed-slot receipt check (`shop26_stage_c.py authorize`) to this
repository's own module, and runs everything else on this interpreter with a fake balatro_native and a fake jackdaw
version first on PYTHONPATH; `sleep` is a stub on PATH. The fake trainer writes the artifact lines the real one writes
(train_ppo_baseline.record_artifact; tests/test_shop26c_teacher.py checks the real ones against the lane's reader). The fake start models are small zips, so the copy's
three parent pins are replaced by their sha256s (the real pins are tested against shop26_check.MODEL_SHA256, and against
the real parents when a copy of them is on disk)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
LANE = ROOT / "scripts/shop26c_mac_lanes.sh"
JD = "0.2.3+scoreapi.597d581"
STARTS = {1: 6_006_272, 2: 6_005_872, 3: 6_006_272}       # the shop13c finals' counters (code_facts 2)
KK_PIN = re.compile(r"^PARENT_SHA256_([123])=([0-9a-f]{64})", re.M)
REAL_PARENTS = (ROOT / f"runs/jackdaw_{JD}",
                Path.home() / f"balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_{JD}",
                Path.home() / f"personal_projects/balatro_rl/jobs/round28/run/runs/jackdaw_{JD}")
ARM_FLAGS = {"shop26cp": "--joker-layer record", "shop26co": "--joker-layer ao1",
             "shop26cot": "--joker-layer ao1 --shop-teacher {kk} --shop-teacher-lineage s{k}"}
OVERRIDES = ("DRY", "PYTHONPATH", "LANE_STEPS", "GATE_EVERY", "NENVS", "TORCH_THREADS", "NATIVE_THREADS",
             "ALLOW_RESTART", "KK_OUT", "BALATRO_DEAL_LOG", "C2_RECEIPT", "C2_RECEIPT_SHA256")

FAKE_TRAINER = r'''
import hashlib, json, math, os, sys, zipfile
from pathlib import Path
a = sys.argv[1:]
def opt(n, d=None):
    return a[a.index(n) + 1] if n in a else d
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps({"argv": a, "deal_log": os.environ.get("BALATRO_DEAL_LOG")}) + "\n")
out = Path(os.environ["FAKE_RUNS"]) / opt("--run-name")
out.mkdir()                                           # the real trainer refuses an existing folder too
src = json.loads(zipfile.ZipFile(opt("--init-from")).read("data"))
n_envs, seed, T = int(opt("--n-envs")), int(opt("--seed")), int(opt("--timesteps"))
c = src["num_timesteps"]
teacher = opt("--shop-teacher")
args = {"init_from": opt("--init-from"), "seed": seed, "seed_in_prefix": "--seed-in-prefix" in a,
        "reseed": "--reseed" in a, "resume": None, "timesteps": T, "n_envs": n_envs, "n_steps": src["n_steps"],
        "joker_layer": opt("--joker-layer"),
        **({"shop_teacher": teacher, "shop_teacher_lineage": opt("--shop-teacher-lineage")} if teacher else {})}
(out / "manifest.json").write_text(json.dumps({          # the fields shop26_stage_c.lane_copy reads, as the trainer
    "args": args, "milestone_anchor": c, "effective": {"seed": seed},       # writes them
    "init_from": {"path": args["init_from"], "sha256": hashlib.sha256(open(args["init_from"], "rb").read()).hexdigest()},
    "joker_layer": {"mode": args["joker_layer"], "first_deals": [str(seed + i) for i in range(n_envs)]},
    **({"shop_teacher": {"lineage": args["shop_teacher_lineage"]}} if teacher else {})}))
B = src["n_steps"] * n_envs
if teacher:                                           # the teacher's log: updates 1-195, the off row at 196
    with open(out / "shop_teacher.jsonl", "w") as f:
        for u in range(1, 197):
            f.write(json.dumps({"update": u, "num_timesteps": c + u * B,
                                **({"teacher": "off"} if u == 196 else {"ce": 1.0})}) + "\n")
shift = int(os.environ.get("FAKE_DEAL_SHIFT", "0"))
prefix_seed = os.environ.get("FAKE_PREFIX_SEED", str(seed))
if os.environ.get("BALATRO_DEAL_LOG") and not os.environ.get("FAKE_NO_DEALS"):
    with open(out / "deal_names.txt", "w") as f:
        for i in range(n_envs):
            f.write(f"env {i} deal 0 {seed + i + shift} (first reset, num_timesteps {c})\n")
        for i in range(n_envs):
            f.write(f"env {i} deal 1 TRAIN{prefix_seed}x{i}_1 (autoreset, num_timesteps {c + 100 + i})\n")
def rec(rel):                                         # train_ppo_baseline.record_artifact
    with open(out / "artifacts.jsonl", "a") as f:
        f.write(json.dumps({"run": opt("--run-name"), "file": rel,
                            "sha256": hashlib.sha256((out / rel).read_bytes()).hexdigest()}, sort_keys=True) + "\n")
def save(p, n):                                       # each lane's zips differ (the run name is in them)
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("data", json.dumps({"num_timesteps": n, "n_steps": src["n_steps"], "n_envs": n_envs,
                                       "_n_updates": 10 * ((n - c) // B), "fake_run": opt("--run-name")}))
final = c + B * math.ceil((T - c) / B)
(out / "ckpt").mkdir()
nxt = c + 50000
while nxt <= final:
    save(out / "ckpt" / f"ppo_{nxt}_steps.zip", nxt)
    last = c + B * ((nxt - c) // B)
    (out / "ckpt" / f"ppo_{nxt}_steps.json").write_text(json.dumps(
        {"milestone": nxt, "num_timesteps": nxt, "anchor": c, "updates": [[10 * ((nxt - c) // B), last, 0.01, 0.1]]}))
    rec(f"ckpt/ppo_{nxt}_steps.zip")
    rec(f"ckpt/ppo_{nxt}_steps.json")
    nxt += 50000
save(out / "final.zip", final)
rec("final.zip")
if teacher:
    rec("shop_teacher.jsonl")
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


def _exe(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)
    return path


def _zip(path: Path, num: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("data", json.dumps({"num_timesteps": num, "n_steps": 512, "n_envs": 5}))


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class Lane:
    """A temporary tree holding a copy of the lane, the stubs and start models (fake ones, or copies of the real
    parents with `real=True`, in which case the lane's pins stay as written)."""

    def __init__(self, tmp: Path, real: Path | None = None):
        self.root = tmp / "root"
        self.script = self.root / "scripts/shop26c_mac_lanes.sh"
        self.script.parent.mkdir(parents=True)
        fake = tmp / "fake"
        pkg = fake / "pkgs/balatro_native"
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text("")
        (pkg / "_native.py").write_text("# fake Stage C module\n")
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
  scripts/shop26_stage_c.py) shift; exec env -u PYTHONPATH "{sys.executable}" "{ROOT}/scripts/shop26_stage_c.py" "$@" ;;
esac
exec "{sys.executable}" "$@"
''')
        self.bin = tmp / "bin"
        _exe(self.bin / "sleep", "#!/bin/sh\nexec /bin/sleep 0.05\n")
        self.pkgs = fake / "pkgs"
        self.module = hashlib.sha256((pkg / "_native.py").read_bytes()).hexdigest()
        self.runs = self.root / f"runs/jackdaw_{JD}"
        text = LANE.read_text()
        for k in (1, 2, 3):
            z = self.runs / f"shop13c_s{k}/final.zip"
            if real is not None:
                z.parent.mkdir(parents=True)
                shutil.copyfile(real / f"shop13c_s{k}/final.zip", z)       # a copy; the source is never touched
            else:
                _zip(z, STARTS[k])
                text = re.sub(rf"^PARENT_SHA256_{k}=[0-9a-f]{{64}}", f"PARENT_SHA256_{k}={_sha(z)}", text, flags=re.M)
        self.script.write_text(text)
        self.kk = tmp / "kk_out"
        self.kk.mkdir()
        self.trainer_log = tmp / "trainer.jsonl"
        self.checks_log = tmp / "checks.jsonl"

    def run(self, run: str, k: int = 1, **extra) -> subprocess.CompletedProcess:
        env = {kk: v for kk, v in os.environ.items() if kk not in OVERRIDES}
        env.update({"PATH": f"{self.bin}:{os.environ['PATH']}", "PYTHONPATH": str(self.pkgs), "PY": str(self.py),
                    "MODULE_SHA256": self.module, "FAKE_RUNS": str(self.runs), "FAKE_LOG": str(self.trainer_log),
                    "FAKE_CHECKS_LOG": str(self.checks_log)})
        if run == "shop26cot":
            env["KK_OUT"] = str(self.kk)
        env.update({key: str(v) for key, v in extra.items()})
        env = {key: v for key, v in env.items() if v is not None and v != "<unset>"}
        return subprocess.run(["bash", str(self.script), run, str(k)], cwd=self.root, env=env, capture_output=True,
                              text=True, timeout=180)

    def dry(self, run: str, k: int = 1, **extra) -> str:
        r = self.run(run, k, DRY=1, **extra)
        assert r.returncode == 0, r.stdout + r.stderr
        return r.stdout.strip().splitlines()[-1]

    def trainer_calls(self) -> list[dict]:
        return [json.loads(x) for x in self.trainer_log.read_text().splitlines()] if self.trainer_log.exists() else []

    def check_calls(self) -> list[list[str]]:
        return [json.loads(x) for x in self.checks_log.read_text().splitlines()] if self.checks_log.exists() else []

    def lane_log(self, run: str) -> str:
        p = self.root / f"logs/shop26c/{run}_lanes.log"
        return p.read_text() if p.exists() else ""


@pytest.fixture
def lane(tmp_path):
    return Lane(tmp_path)


def _expected(lane: Lane, run: str, k: int, start: int, total: int) -> str:
    base = f"runs/jackdaw_{JD}/shop13c_s{k}/final.zip"
    arm = ARM_FLAGS[run].format(kk=lane.kk, k=k)
    return (f"next train {run}_s{k}: BALATRO_DEAL_LOG=2 {lane.py} scripts/train_ppo_baseline.py --init-from {base} "
            "--shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --obs-version v2 "
            "--resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --reseed "
            f"--keep-ckpt 2 --keep-ckpt-at {start + 250_000} {start + 499_200} {start + 500_000} {start + 750_000} "
            f"{arm} --timesteps {total} --seed {k + 80} --run-name {run}_s{k}")


# ------------------------------------------------------------------------------------------------ DRY command lines
@pytest.mark.parametrize("run", ARM_FLAGS)
@pytest.mark.parametrize("k", (1, 2, 3))
def test_dry_prints_the_exact_trainer_command(lane, run, k):
    assert lane.dry(run, k) == _expected(lane, run, k, STARTS[k], STARTS[k] + 1_000_000)
    assert not lane.trainer_calls() and not (lane.runs / f"{run}_s{k}").exists()


@pytest.mark.parametrize("run", ARM_FLAGS)
def test_the_trainer_accepts_the_dry_command(lane, run):
    """The DRY line through train_ppo_baseline's own parser and check_args (no training)."""
    import train_ppo_baseline as t
    words = shlex.split(lane.dry(run, 2))
    p = t.build_parser()
    args = p.parse_args(words[words.index("scripts/train_ppo_baseline.py") + 1:])
    t.check_args(p, args)
    assert args.seed == 82 and t.deal_prefix(args) == "TRAIN82x" and t.reseeded(args) and args.native
    assert args.keep_ckpt == 2 and args.keep_ckpt_at == [STARTS[2] + d for d in (250_000, 499_200, 500_000, 750_000)]
    assert args.joker_layer == ("record" if run == "shop26cp" else "ao1")
    assert getattr(args, "shop_teacher_lineage", None) == ("s2" if run == "shop26cot" else None)
    assert getattr(args, "shop_teacher", None) == (str(lane.kk) if run == "shop26cot" else None)


def test_the_pins_are_the_parents_pins():
    import shop26_check
    pins = {int(k): v for k, v in KK_PIN.findall(LANE.read_text())}
    assert pins == {k: shop26_check.MODEL_SHA256[f"shop13c_s{k}+ov2"] for k in (1, 2, 3)}


def _real_parents() -> Path | None:
    return next((d for d in REAL_PARENTS if all((d / f"shop13c_s{k}/final.zip").exists() for k in (1, 2, 3))), None)


def test_dry_on_the_real_parents(tmp_path):
    """The unpatched pins accept copies of the real shop13c finals; the s1 line has the plan's absolute steps."""
    real = _real_parents()
    if real is None:
        pytest.skip("no copy of the shop13c finals on this machine")
    lane = Lane(tmp_path, real=real)
    for k in (1, 2, 3):
        for run in ARM_FLAGS:
            assert lane.dry(run, k) == _expected(lane, run, k, STARTS[k], STARTS[k] + 1_000_000)
    s1 = lane.dry("shop26co", 1)
    assert "--keep-ckpt-at 6256272 6505472 6506272 6756272" in s1 and "--timesteps 7006272 --seed 81" in s1


# ------------------------------------------------------------------------------------------------ refusals
@pytest.mark.parametrize("kk", ["<unset>", "/nonexistent/kk_out"])
def test_ot_refuses_without_kk_out(lane, kk):
    for dry in ("1", "<unset>"):
        r = lane.run("shop26cot", 1, KK_OUT=kk, DRY=dry)
        assert r.returncode == 2 and "KK_OUT" in r.stdout + r.stderr
    assert not lane.trainer_calls()


@pytest.mark.parametrize("dry", ["1", "<unset>"])
def test_a_wrong_parent_sha256_is_refused(lane, dry):
    _zip(lane.runs / "shop13c_s2/final.zip", STARTS[2] + 1)                  # same layout, other bytes
    r = lane.run("shop26co", 2, DRY=dry)
    assert r.returncode == 1 and "is not the pinned" in r.stderr and not lane.trainer_calls()
    assert not (lane.runs / "shop26co_s2").exists() and lane.dry("shop26co", 1).startswith("next train shop26co_s1")


@pytest.mark.parametrize("left", ["shop26cp_s1", "shop26cp_s1.gates"])
@pytest.mark.parametrize("dry", ["1", "<unset>"])
def test_a_leftover_run_folder_is_refused_and_kept(lane, left, dry):
    d = lane.runs / left
    (d / "ckpt").mkdir(parents=True)
    (d / "ckpt/ppo_6056272_steps.zip").write_text("left by an interrupted attempt")
    r = lane.run("shop26cp", 1, DRY=dry)
    assert r.returncode == 1 and "never resumes" in r.stderr and not lane.trainer_calls()
    assert f"mv runs/jackdaw_{JD}/shop26cp_s1 runs/jackdaw_{JD}/shop26cp_s1_interrupted_" in r.stderr
    assert (d / "ckpt/ppo_6056272_steps.zip").read_text() == "left by an interrupted attempt"   # nothing deleted
    shutil.move(str(d), str(lane.runs / "shop26cp_s1_interrupted_x"))                          # moved aside: restart
    assert lane.dry("shop26cp", 1).startswith("next train shop26cp_s1: ")


# ------------------------------------------------------------------------------------------------ the lane, end to end
SMOKE = {"LANE_STEPS": 102_400, "GATE_EVERY": 50_000}


@pytest.mark.parametrize("run", ARM_FLAGS)
def test_a_fresh_copy_trains_and_passes_every_gate(lane, run):
    r = lane.run(run, 1, **SMOKE)
    assert r.returncode == 0, r.stderr + lane.lane_log(run)
    s, total = STARTS[1], STARTS[1] + 102_400
    (call,) = lane.trainer_calls()
    assert call["deal_log"] == "2"
    assert ["scripts/train_ppo_baseline.py", *call["argv"]] == shlex.split(
        _expected(lane, run, 1, s, total).split(f"{lane.py} ", 1)[1])
    g = {p.name for p in (lane.runs / f"{run}_s1.gates").iterdir()}
    for t in (s + 50_000, s + 100_000):
        assert {f"untrunk_s1_{t}.pass", f"health_s1_{t}.pass", f"stop_s1_{t}.readout"} <= g
    assert {"untrunk_s1_final.pass", "stop_s1_final.readout", "deals_s1.readout", "lane_done"} <= g
    assert not any(n.startswith("stop_") and n.endswith(".pass") for n in g)
    deals = json.loads((lane.runs / f"{run}_s1.gates/deals_s1.readout").read_text())
    assert deals["match"] and deals["want_prefix"] == "TRAIN81x" and deals["first_reset"]["4"] == "85"
    assert "deals s1 match: " in lane.lane_log(run) and f"done {run}_s1" in lane.lane_log(run)
    assert not (lane.runs / f"{run}_s1.lock").exists()


def test_a_finished_copy_is_skipped(lane):
    assert lane.run("shop26co", 3, **SMOKE).returncode == 0
    r = lane.run("shop26co", 3, **SMOKE)
    assert r.returncode == 0 and len(lane.trainer_calls()) == 1 and "shop26co_s3 done: skip" in lane.lane_log("shop26co")


@pytest.mark.parametrize("rc", [3, 2])
def test_a_milestone_s1_s3_readout_never_stops_the_copy(lane, rc):
    t = STARTS[1] + 50_000
    r = lane.run("shop26cot", 1, FAKE_FIRE=f"stop:{t}", FAKE_FIRE_RC=rc, **SMOKE)
    assert r.returncode == 0, r.stderr + lane.lane_log("shop26cot")
    rec = (lane.runs / f"shop26cot_s1.gates/stop_s1_{t}.readout").read_text().splitlines()
    assert rec[-1] == f"exit {rc}" and json.loads(rec[-2])["fired"] == ["fake"]
    assert (lane.runs / "shop26cot_s1.gates/lane_done").exists() and not list(lane.runs.glob("*_gate_*.fired"))
    assert not list(lane.runs.glob("shop26cot_s1_stopped_*"))


@pytest.mark.parametrize("gate", ["health", "untrunk"])
def test_a_fired_stop_ends_its_copy_only(lane, gate):
    t = STARTS[2] + 50_000
    token = str(t) if gate == "health" else f"ppo_{t}_steps.zip"
    r = lane.run("shop26co", 2, FAKE_FIRE=f"{gate}:{token}", **SMOKE)
    assert r.returncode == 0, r.stderr
    assert (lane.runs / f"shop26co_gate_{gate}_s2_{t}.fired").exists()
    assert (lane.runs / f"shop26co_s2_stopped_{t}").is_dir() and not (lane.runs / "shop26co_s2").exists()
    assert "seed stopped: shop26co_s2" in lane.lane_log("shop26co")
    r = lane.run("shop26co", 2, **SMOKE)                                     # the copy stays stopped
    assert r.returncode == 0 and len(lane.trainer_calls()) == 1
    r = lane.run("shop26co", 1, **SMOKE)                                     # another copy of the arm still trains
    assert r.returncode == 0 and (lane.runs / "shop26co_s1.gates/lane_done").exists()


def test_a_rollout_other_than_2560_stops_the_copy(lane):
    r = lane.run("shop26cp", 3, NENVS=4, **SMOKE)
    assert r.returncode == 0
    assert list(lane.runs.glob("shop26cp_gate_rollout_s3_*.fired")) and list(lane.runs.glob("shop26cp_s3_stopped_*"))


@pytest.mark.parametrize("fault", [{"FAKE_DEAL_SHIFT": 1}, {"FAKE_PREFIX_SEED": 99}, {"FAKE_NO_DEALS": 1}])
def test_a_deal_mismatch_or_missing_record_is_a_fault_without_lane_done(lane, fault):
    """Plan 7 (Sol code review r1 finding 2): a first-reset deal other than K+80..K+84, an autoreset prefix other than
    TRAIN{K+80}x, or no complete first-deal record is an implementation fault: the copy ends without lane_done, and a
    rerun (which finds final.zip) ends the same way without training again."""
    for attempt in (1, 2):
        r = lane.run("shop26cp", 2, **fault, **SMOKE)
        assert r.returncode == 1, (attempt, r.stderr + lane.lane_log("shop26cp"))
        assert not (lane.runs / "shop26cp_s2.gates/lane_done").exists()
        assert lane.lane_log("shop26cp").count("FAULT shop26cp_s2") == attempt
    assert len(lane.trainer_calls()) == 1
    readout = lane.runs / "shop26cp_s2.gates/deals_s2.readout"
    if "FAKE_NO_DEALS" in fault:
        assert not readout.exists()
    else:
        assert not json.loads(readout.read_text())["match"] and "deals s2 MISMATCH" in lane.lane_log("shop26cp")


def test_the_lane_refuses_a_module_other_than_the_pin(lane):
    r = lane.run("shop26cp", 1, MODULE_SHA256="0" * 64)
    assert r.returncode == 2 and "refuse to start" in r.stdout and not lane.trainer_calls()


# ------------------------------------------------------------------------------------------------ the production schedule
@pytest.mark.parametrize("extra", [{"GATE_EVERY": 1_000_001}, {"GATE_EVERY": 50_000},
                                   {"LANE_STEPS": 1_000_000, "GATE_EVERY": 250_001}, {"LANE_STEPS": 1_000_001}])
def test_a_full_budget_lane_refuses_a_cadence_override(lane, extra):
    """Sol code review r2 finding 3: a full-budget lane runs the frozen gate schedule (+250k, +500k, +750k with update
    health); a cadence override is for a short smoke only, and no lane runs past the frozen budget."""
    for dry in ("1", "<unset>"):
        r = lane.run("shop26co", 1, DRY=dry, **extra)
        assert r.returncode == 2 and "refuse to start" in r.stdout + r.stderr, r.stdout + r.stderr
    assert not lane.trainer_calls() and not (lane.runs / "shop26co_s1").exists()


def _admit(lane: Lane, monkeypatch, run: str, k: int = 1) -> dict:
    """shop26_stage_c.lane_copy on a copy this lane trained (the fake parents' sha256s stand in for the pins), with the
    sha256 of the final.zip on disk as the evaluator's model hash."""
    import shop26_stage_c as sc
    monkeypatch.setattr(sc, "PARENT_SHA256", {kk: _sha(lane.runs / f"shop13c_s{kk}/final.zip") for kk in (1, 2, 3)})
    return sc.lane_copy(f"{run}_s{k}+ov2", lane.root, model_sha=_sha(lane.runs / f"{run}_s{k}/final.zip"))


def test_a_full_budget_copy_records_its_artifacts_and_is_admitted(lane, monkeypatch):
    """Sol code review r2 (round 1 finding 4, finding 3): lane_done is the completion record, with the sha256 of every
    artifact the evaluation and the probe gates read and the production gate records; admission accepts it, and refuses
    the other lane's same-budget final.zip swapped into the folder with every record left in place."""
    for run in ("shop26co", "shop26cot"):
        r = lane.run(run, 1)
        assert r.returncode == 0, r.stderr + lane.lane_log(run)
    s, m = STARTS[1], STARTS[1] + 500_000
    d = lane.runs / "shop26cot_s1"
    rec = json.loads((lane.runs / "shop26cot_s1.gates/lane_done").read_text())
    assert rec["files"] == {f: _sha(d / f) for f in ("manifest.json", "artifacts.jsonl", "final.zip",
                                                     f"ckpt/ppo_{m}_steps.zip", f"ckpt/ppo_{m}_steps.json",
                                                     "shop_teacher.jsonl")}
    assert (rec["run"], rec["lineage"], rec["seed"], rec["start"]) == ("shop26cot", 1, 81, s)
    assert (rec["lane_steps"], rec["gate_every"], rec["waived"]) == (1_000_000, 250_000, [])
    assert {f"health_s1_{s + t}.pass" for t in (250_000, 500_000, 750_000)} <= set(rec["gates"])
    assert _admit(lane, monkeypatch, "shop26cot")["record"] == rec
    _admit(lane, monkeypatch, "shop26co")
    shutil.copyfile(lane.runs / "shop26co_s1/final.zip", d / "final.zip")
    with pytest.raises(SystemExit, match="completion record"):
        _admit(lane, monkeypatch, "shop26cot")


def test_sol_r3_f2_a_finalization_retry_refuses_substituted_weights(lane, monkeypatch):
    """Sol code review r3 finding 2, its probe with the real lane and the stub trainer: a stop before lane_done (the
    marker moved aside), the matched O copy's final.zip and +500k milestone copied into OT's folder, OT's manifest,
    sidecar, teacher log and gate files left intact. The lane's `how=final` retry reused the gate files and wrote a new
    completion record, which lane_copy and gate_models("took") then admitted. Now the retry compares the artifacts with
    what the trainer recorded at each save and refuses (restart from the parent); a completion record forged over the
    substituted files, as the retry wrote it before, is refused by lane_copy and both probe gates."""
    import shop26_probe as pr
    for run in ("shop26cp", "shop26co", "shop26cot"):
        r = lane.run(run, 1)
        assert r.returncode == 0, r.stderr + lane.lane_log(run)
    d, o, m = lane.runs / "shop26cot_s1", lane.runs / "shop26co_s1", STARTS[1] + 500_000
    g = lane.runs / "shop26cot_s1.gates"
    done = json.loads((g / "lane_done").read_text())
    shutil.move(str(g / "lane_done"), str(lane.runs / "lane_done.aside"))
    for rel in ("final.zip", f"ckpt/ppo_{m}_steps.zip"):
        shutil.copyfile(o / rel, d / rel)
    r = lane.run("shop26cot", 1)
    assert r.returncode != 0 and not (g / "lane_done").exists(), r.stderr + lane.lane_log("shop26cot")
    assert "restart" in r.stderr and len(lane.trainer_calls()) == 3
    forged = dict(done, files={**done["files"], **{rel: _sha(d / rel) for rel in ("final.zip", f"ckpt/ppo_{m}_steps.zip")}})
    (g / "lane_done").write_text(json.dumps(forged, indent=1, sort_keys=True) + "\n")
    with pytest.raises(SystemExit, match="trainer"):
        _admit(lane, monkeypatch, "shop26cot")
    for gate in ("took", "stayed"):
        with pytest.raises(SystemExit, match="trainer"):
            pr.gate_models(gate, "s1", lane.root)


@pytest.mark.parametrize("case", ["untouched", "no artifact lines", "substituted"])
def test_r3_f2_a_finalization_retry_completes_only_on_the_recorded_artifacts(lane, case):
    """The positive control of finding 2: a stop before lane_done with nothing else touched finishes on the retry, with
    the same completion record and no second training; with the trainer's artifact lines missing (no evidence) or a
    file replaced, the retry refuses and the copy restarts from its parent."""
    assert lane.run("shop26co", 1, **SMOKE).returncode == 0
    d, g = lane.runs / "shop26co_s1", lane.runs / "shop26co_s1.gates"
    done = (g / "lane_done").read_text()
    (g / "lane_done").unlink()
    if case == "no artifact lines":
        (d / "artifacts.jsonl").unlink()
    if case == "substituted":
        (d / "final.zip").write_bytes((d / "final.zip").read_bytes() + b" ")
    r = lane.run("shop26co", 1, **SMOKE)
    assert len(lane.trainer_calls()) == 1
    if case == "untouched":
        assert r.returncode == 0 and (g / "lane_done").read_text() == done, r.stderr
    else:
        assert r.returncode == 1 and not (g / "lane_done").exists() and "restarts from its parent" in r.stderr


@pytest.mark.parametrize("gate", ["untrunk", "health"])
def test_sol_r3_f2_a_gate_pass_is_bound_to_the_artifact_it_checked(lane, gate):
    """A gate pass left by an earlier attempt is reused only for the artifact it checked: a retry that finds the
    milestone replaced after its pass refuses before any completion record."""
    r = lane.run("shop26co", 2, **SMOKE)
    assert r.returncode == 0, r.stderr
    d, g, t = lane.runs / "shop26co_s2", lane.runs / "shop26co_s2.gates", STARTS[2] + 50_000
    rec = json.loads((g / f"{gate}_s2_{t}.pass").read_text())
    rel = f"ckpt/ppo_{t}_steps.{'zip' if gate == 'untrunk' else 'json'}"
    assert rec == {"artifact": rel, "sha256": _sha(d / rel)}
    (g / "lane_done").unlink()
    (d / rel).write_bytes((d / rel).read_bytes() + b" ")
    r = lane.run("shop26co", 2, **SMOKE)
    assert r.returncode != 0 and not (g / "lane_done").exists() and "restart" in r.stderr


@pytest.mark.parametrize("extra", [SMOKE, {"LANE_STEPS": 999_999, "GATE_EVERY": 1_000_001}])
def test_a_short_budget_copy_is_never_admitted(lane, monkeypatch, extra):
    """A smoke budget may override the cadence (999,999 steps still lands final.zip on +1,000,960); its record names the
    budget and the schedule it ran, and admission refuses it."""
    r = lane.run("shop26cp", 1, **extra)
    assert r.returncode == 0, r.stderr + lane.lane_log("shop26cp")
    rec = json.loads((lane.runs / "shop26cp_s1.gates/lane_done").read_text())
    assert (rec["lane_steps"], rec["gate_every"]) == (extra["LANE_STEPS"], extra["GATE_EVERY"])
    with pytest.raises(SystemExit, match="budget"):
        _admit(lane, monkeypatch, "shop26cp")


@pytest.mark.parametrize("k", (1, 2, 3))
def test_keep_ckpt_keeps_every_gate_and_the_probe_checkpoint(lane, k):
    """The DRY line's retention through the trainer's own pruning rule (train_ppo_baseline.ckpt_to_prune), one save
    at a time as the milestone callback writes them: the gate milestones +250k, +500k (the probe checkpoint after
    update 195) and +750k survive to the end, so the lane's gates find them however late it polls."""
    import train_ppo_baseline as t
    words = shlex.split(lane.dry("shop26co", k))
    args = t.build_parser().parse_args(words[words.index("scripts/train_ppo_baseline.py") + 1:])
    start = STARTS[k]
    on_disk: list[int] = []
    for i in range(1, 21):                                            # milestones START + 50k .. START + 1M
        on_disk.append(start + i * 50_000)
        drop = t.ckpt_to_prune(on_disk, set(on_disk), args.keep_ckpt, 1_000_000, start, keep_at=tuple(args.keep_ckpt_at))
        on_disk = [s for s in on_disk if s not in drop]
        assert {start + d for d in (250_000, 500_000, 750_000) if d <= i * 50_000} <= set(on_disk)
    assert set(on_disk) == {start + d for d in (250_000, 500_000, 750_000, 950_000, 1_000_000)}
